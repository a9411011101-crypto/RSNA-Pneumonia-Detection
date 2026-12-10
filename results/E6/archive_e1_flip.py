"""Archive only the horizontal view for formal E1 exploratory transfer."""
import argparse
from contextlib import nullcontext
from pathlib import Path
import json

import numpy as np
from PIL import Image

from src import leaderboard as lb
from src.dataset import inspect_cache, sha256
from src.e1 import cache_paths, layout
from src.e6_roi_pilot import stage_images
from src.leaderboard_batch import batches
from src.progress import event


def run(args):
    import torch
    if not torch.cuda.is_available():
        raise RuntimeError("Select a Colab GPU runtime")
    from ultralytics import __version__
    if __version__ != "8.3.40":
        raise ValueError("Expected Ultralytics 8.3.40")
    weight, proof = lb.checkpoint_source(args.project,"E1")
    official = json.loads((lb.REPO/"results/external/external_evaluation_manifest.json").read_bytes())
    args.work.mkdir(parents=True,exist_ok=True)
    if args.split_name == "test":
        ids,_,sample = lb.stage2_ids(args.project,args.sample)
        if sample!=official["sample_sha256"] or sha256(args.test,show_progress=True)!=official["test_zip_sha256"]:
            raise ValueError("Official Stage 2 source differs")
        identity = {"image_source":official["test_zip_sha256"],"sample":sample}
        context = lb.dicoms(args.test,ids,args.work)
    else:
        split_bytes = args.split.read_bytes()
        freeze = json.loads((lb.REPO/"results/E7/round2/soft_nms_score_freeze.json").read_bytes())
        from hashlib import sha256 as digest
        split_sha = digest(split_bytes).hexdigest()
        if split_sha!=freeze["source"]["phase1_split_sha256"]:
            raise ValueError("Fixed E3 split differs")
        split = json.loads(split_bytes)
        if (len(split["calibration"]),len(split["held_out"]),len(set(split["calibration"]+split["held_out"])))!=(2668,2669,5337):
            raise ValueError("Fixed E3 roles overlap")
        ids = split[args.split_name]
        arc,meta = cache_paths(args.project)
        _, source_split = layout(args.project)
        _,provenance,_ = inspect_cache(arc,meta,source_split)
        cache = provenance["zip_sha256"]
        images = stage_images(args.project,args.work,ids,cache)
        context = nullcontext((images,{}))
        identity = {"image_source":cache,"split":split_sha}
    settings = {**identity,**proof,"model":"E1","partition":args.split_name,"view":"horizontal_flip",
                "batch":16,"floor":.001,"nms_iou":.70,"max_det":300,"image_size":512,
                "dtype":"float32","ultralytics":__version__,"torch":torch.__version__,
                "implementation_sha256":sha256(Path(__file__))}
    folder = args.output/args.split_name
    folder.mkdir(parents=True,exist_ok=True)
    if (folder/"manifest.json").is_file():
        batches(folder,settings,ids)
        return
    model = lb.detector_for("E1",weight,args.project)
    with context as (images,_):
        def predict(batch):
            prepared = []
            for pid in batch:
                if args.split_name=="test":
                    path = images/f"{pid}.dcm"
                    image = lb.prepare_image(path,lb.dicom_dimensions(path))
                else:
                    with Image.open(images/f"{pid}.png") as image_file:
                        image = np.array(image_file.convert("RGB"))
                pixels = np.asarray(image)
                if pixels.shape!=(512,512,3):
                    raise ValueError("Expected the original 512px RGB input frame")
                prepared.append(np.ascontiguousarray(pixels[:,::-1]))
            out = model.predict(prepared,imgsz=512,conf=.001,iou=.70,max_det=300,batch=16,
                                device=0,half=False,verbose=False)
            records = []
            for pid,pred in zip(batch,out,strict=True):
                if pred.orig_shape!=(512,512):
                    raise ValueError("Flip output coordinate frame differs")
                records.append({"patientId":pid,"boxes":[[s,*b] for s,b in zip(
                    pred.boxes.conf.cpu().tolist(),pred.boxes.xyxy.cpu().tolist(),strict=True)]})
            event(f"Peak allocated CUDA bytes={torch.cuda.max_memory_allocated()}")
            return records
        batches(folder,settings,ids,predict)


if __name__ == "__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("split_name",choices=("calibration","held_out","test"))
    for key in ("project","work","output","split","sample","test"):
        p.add_argument("--"+key,type=Path,required=True)
    run(p.parse_args())
