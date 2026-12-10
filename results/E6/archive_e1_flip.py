"""Archive only the horizontal view for formal E1 exploratory transfer."""
import argparse
from contextlib import nullcontext
from pathlib import Path
import json
from tempfile import TemporaryDirectory
from zipfile import ZipFile
from hashlib import sha256 as digest

import numpy as np
from PIL import Image

from src import leaderboard as lb
from src.dataset import inspect_cache, sha256, require_ssd, write_json
from src.e1 import cache_paths, layout
from src.leaderboard_batch import batches
from src.progress import event, work_progress


def validation_members(ids, validation, members):
    if len(ids) != len(set(ids)) or not set(ids) <= set(validation):
        raise ValueError("Requested Validation IDs are duplicated or outside formal Validation")
    names = {pid: f"images/val/{pid}.png" for pid in ids}
    missing = sum(member not in members for member in names.values())
    if missing:
        raise ValueError(f"Validation ZIP is missing {missing}/{len(ids)} canonical images/val PNGs")
    return names


def preflight(args):
    official = json.loads((lb.REPO/"results/external/external_evaluation_manifest.json").read_bytes())
    freeze = json.loads((lb.REPO/"results/E7/round2/soft_nms_score_freeze.json").read_bytes())
    raw = args.split.read_bytes()
    split_sha = digest(raw).hexdigest()
    if split_sha != freeze["source"]["phase1_split_sha256"]:
        raise ValueError("Fixed E3 split SHA-256 differs from historical Freeze")
    split = json.loads(raw)
    cal, hold = split["calibration"], split["held_out"]
    arc,meta = cache_paths(args.project)
    _,source_split = layout(args.project)
    groups,provenance,members = inspect_cache(arc,meta,source_split)
    if ((len(cal),len(hold),len(set(cal+hold))) != (2668,2669,5337)
            or set(cal+hold) != set(groups["val"])):
        raise ValueError("E3 roles do not partition formal Validation")
    maps = {name:validation_members(ids,groups["val"],members)
            for name,ids in (("calibration",cal),("held_out",hold))}
    ids,_,sample = lb.stage2_ids(args.project,args.sample)
    if sample != official["sample_sha256"] or len(ids)!=3000 or len(set(ids))!=3000:
        raise ValueError("Stage 2 sample identity differs")
    with ZipFile(args.test) as archive:
        test_members = lb.zip_members(archive,ids)
    maps["test"] = test_members
    event(f"Source coverage PASS: Calibration {len(cal)}/2668 and Holdout {len(hold)}/2669 under images/val; "
          f"Test {len(test_members)}/3000 DICOM members; E3 SHA-256 {split_sha}")
    return split, ids, maps, arc, provenance, official, split_sha


def stage_validation(archive, work, names, provenance):
    target = work/"validation-images-v13"
    receipt = target/"manifest.json"
    if target.exists():
        saved = json.loads(receipt.read_bytes())
        if saved["cache"] != provenance or set(saved["images"]) != set(names):
            raise ValueError("Existing SSD Validation cache identity differs")
        with work_progress("Verify staged Validation PNGs",len(names),unit="image") as tick:
            for pid, expected in saved["images"].items():
                if sha256(target/f"{pid}.png") != expected:
                    raise ValueError("Staged Validation PNG digest differs")
                tick()
        return target
    if sha256(archive,show_progress=True) != provenance["zip_sha256"]:
        raise ValueError("Formal PNG cache SHA-256 differs")
    with ZipFile(archive) as source:
        require_ssd(work,sum(source.getinfo(n).file_size for n in names.values())+2**30)
        with TemporaryDirectory(dir=work) as temp:
            pending = Path(temp)/"validated"
            pending.mkdir()
            hashes = {}
            with work_progress("Stage Validation PNGs",len(names),unit="image") as tick:
                for pid, name in names.items():
                    data = source.read(name)
                    (pending/f"{pid}.png").write_bytes(data)
                    hashes[pid] = digest(data).hexdigest()
                    tick()
            write_json(pending/"manifest.json",{"cache":provenance,"images":hashes})
            pending.rename(target)
    return target


def run(args):
    split, test_ids, maps, arc, provenance, official, split_sha = preflight(args)
    if args.split_name == "preflight":
        if sha256(arc,show_progress=True) != provenance["zip_sha256"]:
            raise ValueError("Formal Validation PNG cache SHA-256 differs")
        if sha256(args.test,show_progress=True) != official["test_zip_sha256"]:
            raise ValueError("Official Stage 2 ZIP SHA-256 differs")
        event("All three partitions have complete source coverage and verified archive digests")
        return
    import torch
    if not torch.cuda.is_available():
        raise RuntimeError("Select a Colab GPU runtime")
    from ultralytics import __version__
    if __version__ != "8.3.40":
        raise ValueError("Expected Ultralytics 8.3.40")
    weight, proof = lb.checkpoint_source(args.project,"E1")
    args.work.mkdir(parents=True,exist_ok=True)
    if args.split_name == "test":
        ids = test_ids
        if sha256(args.test,show_progress=True)!=official["test_zip_sha256"]:
            raise ValueError("Official Stage 2 source differs")
        identity = {"image_source":official["test_zip_sha256"],"sample":official["sample_sha256"]}
        context = lb.dicoms(args.test,ids,args.work)
    else:
        ids = split[args.split_name]
        images = stage_validation(arc,args.work,maps[args.split_name],provenance)
        context = nullcontext((images,{}))
        identity = {"image_source":provenance["zip_sha256"],"split":split_sha}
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
    p.add_argument("split_name",choices=("preflight","calibration","held_out","test"))
    for key in ("project","work","output","split","sample","test"):
        p.add_argument("--"+key,type=Path,required=True)
    run(p.parse_args())
