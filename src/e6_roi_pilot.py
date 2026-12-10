"""E6 Train-only ROI pilot with verified inputs and a resumable private feature cache."""

import argparse
from collections import Counter, defaultdict, deque
import csv
from datetime import datetime, timedelta, timezone
import hashlib
from importlib.metadata import version
import json
import math
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter
from urllib.request import urlopen
from zipfile import ZipFile

import numpy as np
from sklearn.metrics import average_precision_score, roc_auc_score

from results.E7.round2.e1_transfer_complement import classify, metrics
from results.E7.round2.soft_nms_last import linear_trace
from src.analysis import read_predictions, verified_receipt
from src.dataset import atomic_output, copy_progress, inspect_cache, require_ssd, sha256, write_json
from src.e1 import REPO, cache_paths, layout, verified_split
from src.e7_learned_quality import FEATURES, candidate_features, fit_classifier, partition, rescore
from src.e7_quality_pilot import immutable, model_json, train_metadata, verify_model_scores
from src.execution_monitor import resources
from src.progress import event, stage, work_progress
from src.run import box_assignments
from src.rsna_reference import overlap
from src.s2_scaling import SIZES, size_index

CONFIG = REPO / "configs/E6-roi-pilot.json"
EVIDENCE = REPO / "results/E7/round2/quality-pilot-acceptance.json"
ROLES = ("quality_fit", "quality_dev")


def read(path):
    return json.loads(path.read_bytes())


def payload_digest(raw):
    return hashlib.sha256(raw).hexdigest()


def load_inputs(project, evidence):
    accepted = read(EVIDENCE)
    if sha256(evidence) != accepted["zip_sha256"]:
        raise ValueError("Archived E7 Pilot evidence ZIP SHA-256 differs")
    with ZipFile(evidence) as bundle:
        source = {name:bundle.read(name) for name in ("pilot_plan/plan_receipt.json", "quality/full.json",
                  "quality/summary.json", *(f"{r}/predictions_manifest.json" for r in ROLES))}
    plan, model, quality = (json.loads(source[k]) for k in
                            ("pilot_plan/plan_receipt.json", "quality/full.json", "quality/summary.json"))
    _, split = layout(project)
    formal = read(REPO/"configs/E0.json")["rerun"]
    groups, _ = verified_split(split, formal)
    if (plan["formal_split_sha256"] != formal["split_hashes"] or
            any(sha256(project/"stage_2"/n) != h for n,h in plan["source_csv_sha256"].items())):
        raise ValueError("Original RSNA Train annotations or split differ")
    with (split/"train_split.csv").open(encoding="utf-8-sig",newline="") as stream:
        roles, _ = partition(list(csv.DictReader(stream)),groups["val"],read(REPO/"configs/E7-learned-quality.json"))
    if payload_digest((json.dumps(roles,ensure_ascii=False,indent=2)+"\n").encode()) != plan["private_roles_sha256"]:
        raise ValueError("Original quality-fit/dev roles differ")
    metadata = train_metadata(project, set(roles["quality_fit"])|set(roles["quality_dev"]))
    pilot = project/"E7/learned-quality/e7-quality-pilot-v1.2"
    rows, source_hashes, cache_hashes = {}, {}, set()
    for role in ROLES:
        path=f"{role}/predictions_manifest.json"
        local=pilot/role
        if (local/"predictions_manifest.json").read_bytes() != source[path]:
            raise ValueError(f"Expected archived private manifest for {role}")
        marker=json.loads(source[path])
        if (not verified_receipt(local,"predictions_manifest.json",marker["settings"],["predictions.jsonl"]) or
                marker["settings"]["role"]!=role or marker["settings"]["coordinates"]!="1024px XYWH"):
            raise ValueError(f"Candidate source mismatch in {role}")
        rows[role]=read_predictions(local/"predictions.jsonl",roles[role])
        if any((r["group"],r["gt"])!=metadata[r["patientId"]] for r in rows[role]):
            raise ValueError(f"Ground truth differs for {role}")
        source_hashes[role]={"manifest_sha256":payload_digest(source[path]),
                             "predictions_sha256":marker["files"]["predictions.jsonl"]["sha256"]}
        cache_hashes.add(marker["settings"]["cache_zip_sha256"])
    cache_sha, = cache_hashes
    return rows,model,quality,source_hashes,plan["private_roles_sha256"],cache_sha


def roi_pixels(image, xywh, crop):
    from PIL import Image, ImageOps

    if image.size!=(crop["source_resolution"],)*2:
        raise ValueError("Unexpected source PNG resolution")
    x,y,w,h=xywh
    if not (0<=x<x+w<=1024 and 0<=y<y+h<=1024):
        raise ValueError("Invalid native ROI geometry")
    margin=crop["margin_per_edge"]
    scale=crop["source_resolution"]/crop["native_coordinates"]
    left,top=max(0,math.floor((x-margin*w)*scale)),max(0,math.floor((y-margin*h)*scale))
    right,bottom=min(image.width,math.ceil((x+(1+margin)*w)*scale)),min(image.height,math.ceil((y+(1+margin)*h)*scale))
    cut=image.convert("L").crop((left,top,right,bottom))
    return ImageOps.pad(cut,(crop["input_resolution"],)*2,Image.Resampling.BILINEAR,
                        color=crop["padding_gray"]).convert("RGB")


def selected_fit(records, seed, negative_limit):
    """Fit-only deterministic balancing across error type and original score bands."""
    positives={i for i,r in enumerate(records) if r["tp"]}
    groups=defaultdict(list)
    for i,row in enumerate(records):
        if not row["tp"]:
            band=sum(row["box"][0]>t for t in (.01,.05,.10))
            key=f"{seed}|{row['image']}|{row['rank']}".encode()
            groups[row["kind"],band].append((payload_digest(key),i))
    queues=[deque(i for _,i in sorted(groups[key])) for key in sorted(groups)]
    picks=set()
    while queues and len(picks)<negative_limit:
        for queue in queues:
            picks.add(queue.popleft())
            if len(picks)==negative_limit:
                break
        queues=[q for q in queues if q]
    return sorted(positives|picks)


def quality_records(rows,cuts,role):
    records=[]
    with work_progress(f"Index {role} boxes and labels",len(rows),unit="image") as tick:
        for index,row in enumerate(rows):
            boxes=row["predictions"]
            features=candidate_features([[b[0],*b[2:]] for b in boxes],1024,1024)
            matches,kinds=classify(list(enumerate(boxes)),row["gt"])
            by_box={i:g for g,i in matches.items()}
            oracle_iou=box_assignments([(b[0],b[2:]) for b in boxes],row["gt"],math.nextafter(.65,1.))
            high={i for i,g,_ in oracle_iou if g is not None}
            for i,box in enumerate(boxes):
                target=by_box.get(i)
                records.append({"key":[role,row["patientId"],i],"image":index,"rank":i,"box":box,"features":features[i],
                    "tp":int(i in by_box), "kind":kinds[i],"small":target is not None and size_index(row["gt"][target],cuts)==0,
                    "target":target,"iou":max((overlap(box[2:],g) for g in row["gt"]),default=0.),
                    "high_iou_tp":int(i in high)})
            tick(boxes=len(records))
    return records


def verify_baseline(records, original, historical, tolerance):
    def arrays(role):
        values=records[role]
        return np.asarray([r["features"] for r in values]),[r["tp"] for r in values]
    x,y=arrays("quality_fit")
    dev,labels=arrays("quality_dev")
    if original["features"]!=list(FEATURES) or original["classes"]!=[0,1]:
        raise ValueError("Original model feature order differs")
    for role,observed in (("quality_fit",y),("quality_dev",labels)):
        expected_count=historical["counts"][role]
        if (len(observed),sum(observed))!=(expected_count["candidates"],expected_count["tp"]):
            raise ValueError(f"Historical candidate labels differ in {role}")
    model=fit_classifier(x,y,c=1.)
    artifact=model_json(model,FEATURES)
    if any(not np.allclose(artifact[k],original[k],rtol=1e-5,atol=1e-7) for k in
           ("mean","scale","coefficients","intercept")):
        raise ValueError("Full-fit baseline coefficients differ from original Run")
    actual=average_precision_score(labels,model.predict_proba(dev)[:,1])
    expected=historical["results"]["full"]["classification"]["candidate_average_precision"]
    if abs(actual-expected)>tolerance:
        raise ValueError("Full-fit baseline AP failed historical parity")
    return {"historical_dev_ap":expected,"reproduced_dev_ap":actual,
            "scope":"historical full-fit parity; paired ROI arms share the same capped fit sample"}


def stage_images(project, work, selected, expected_sha):
    archive,meta=cache_paths(project)
    _,split=layout(project)
    _,provenance,members=inspect_cache(archive,meta,split)
    if provenance["zip_sha256"]!=expected_sha:
        raise ValueError("Image cache digest differs from original Pilot")
    selected=sorted(set(selected))
    names=[f"images/train/{pid}.png" for pid in selected]
    target=work/"images"
    marker=target/"manifest.json"
    if marker.exists():
        prior=read(marker)
        if prior["provenance"]!=provenance or list(prior["images"])!=selected:
            raise ValueError("SSD images belong to a different ROI Run")
        with work_progress("Verify staged Train PNGs",len(selected),unit="image") as tick:
            for pid,digest in prior["images"].items():
                if sha256(target/f"{pid}.png")!=digest:
                    raise ValueError("Staged PNG SHA-256 differs")
                tick()
        return target
    require_ssd(work,archive.stat().st_size+sum(members[n] for n in names)+2**30)
    with TemporaryDirectory(dir=work) as directory:
        tmp=Path(directory)
        local=tmp/"cache.zip"
        copy_progress(archive,local,"Drive to SSD")
        if sha256(local,show_progress=True)!=expected_sha:
            raise ValueError("Official PNG ZIP failed SHA-256 verification")
        stage_dir=tmp/"images"
        stage_dir.mkdir()
        images={}
        with ZipFile(local) as bundle, work_progress("Extract selected Train PNGs",len(selected),unit="image") as tick:
            for pid,n in zip(selected,names,strict=True):
                payload=bundle.read(n)
                (stage_dir/f"{pid}.png").write_bytes(payload)
                images[pid]=payload_digest(payload)
                tick()
        write_json(stage_dir/"manifest.json",{"provenance":provenance,"images":images})
        stage_dir.rename(target)
    return target


def official_weights(path, config):
    from tqdm.auto import tqdm

    if not path.exists():
        path.parent.mkdir(parents=True,exist_ok=True)
        with atomic_output(path) as pending, urlopen(config["url"],timeout=60) as response, pending.open("wb") as f:
            total=int(response.headers.get("Content-Length",0))
            if total:
                with tqdm(desc="Official ImageNet download",total=total,unit="B",unit_scale=True) as progress:
                    while block:=response.read(1024**2):
                        f.write(block)
                        progress.update(len(block))
            else:
                event("Official ImageNet download | size unavailable")
                while block:=response.read(1024**2):
                    f.write(block)
            f.flush()
            if sha256(pending)!=config["sha256"]:
                raise ValueError("Downloaded ImageNet weights SHA-256 differs")
    if sha256(path)!=config["sha256"]:
        raise ValueError("Expected only the verified unadapted ImageNet weights")
    return path


def encoder(weights, config):
    import torch
    import torchvision
    from torchvision.models import resnet18

    if not torch.cuda.is_available() or "T4" not in torch.cuda.get_device_name(0):
        raise RuntimeError("Formal pilot requires a CUDA Tesla T4 runtime")
    torch.manual_seed(42)
    torch.backends.cudnn.benchmark=False
    torch.backends.cuda.matmul.allow_tf32=False
    torch.backends.cudnn.allow_tf32=False
    model=resnet18(weights=None)
    model.load_state_dict(torch.load(weights,map_location="cpu",weights_only=True),strict=True)
    model.fc=torch.nn.Identity()
    model.requires_grad_(False)
    return model.eval().to("cuda"),{"torch":torch.__version__,"torchvision":torchvision.__version__,
                                  "cuda":torch.version.cuda,"gpu":torch.cuda.get_device_name(0)}


def extract_batch(records, images, model, crop):
    import torch
    from PIL import Image

    tiles=[]
    current,pixels=None,None
    for record in records:
        pid=record["key"][1]
        if pid!=current:
            with Image.open(images/f"{pid}.png") as image:
                pixels=image.copy()
            current=pid
        tiles.append(np.asarray(roi_pixels(pixels,record["box"][2:],crop)))
    x=torch.from_numpy(np.stack(tiles)).to(device="cuda",dtype=torch.float32).permute(0,3,1,2)/255.
    mean=x.new_tensor([.485,.456,.406])[None,:,None,None]
    std=x.new_tensor([.229,.224,.225])[None,:,None,None]
    with torch.inference_mode():
        return model((x-mean)/std).cpu().numpy()


def cached_batch(folder, number, keys, width, compute):
    """Receipt commits one batch after data; interrupted uncommitted writes can be replaced."""
    name=f"batch-{number:05d}"
    path,receipt=folder/f"{name}.npy",folder/f"{name}.json"
    identity=payload_digest((json.dumps(keys,separators=(",",":"))+"\n").encode())
    expected={"keys_sha256":identity,"rows":len(keys),"features":width}
    def check():
        values=np.load(path,allow_pickle=False)
        if values.shape!=(len(keys),width) or values.dtype!=np.float32 or not np.isfinite(values).all():
            raise ValueError("ROI embedding dimensions, dtype or values differ")
        return values
    if receipt.exists():
        old=read(receipt)
        if not path.is_file() or {**expected,"sha256":sha256(path)}!=old:
            raise ValueError("Committed ROI batch failed Resume verification")
        return check(),True
    values=compute()
    if values.shape!=(len(keys),width) or values.dtype!=np.float32 or not np.isfinite(values).all():
        raise ValueError("Invalid new ROI batch")
    with atomic_output(path) as pending, pending.open("wb") as out:
        np.save(out,values,allow_pickle=False)
    write_json(receipt,{**expected,"sha256":sha256(path)})
    return check(),False


def extract_all(records, images, model, run, config):
    batch=config["encoder"]["batch"]
    feature_dir=run/"features"
    feature_dir.mkdir(exist_ok=True)
    keys=[r["key"] for r in records]
    # Atomic index also preserves original coordinates and all downstream labels.
    immutable(feature_dir/"index.json",records)
    smoke_dir=run/"smoke"
    smoke_dir.mkdir(exist_ok=True)
    import torch

    with stage("T4 Smoke and verified batch reuse"):
        sample=records[:min(len(records),batch)]
        sample_keys=keys[:len(sample)]
        width=config["encoder"]["features"]
        smoke,already=cached_batch(smoke_dir,0,sample_keys,width,
                                   lambda:extract_batch(sample,images,model,config["crop"]))
        again,reused=cached_batch(smoke_dir,0,sample_keys,width,
                                  lambda:(_ for _ in ()).throw(RuntimeError("Smoke cache was not reused")))
        if not reused or not np.array_equal(smoke,again):
            raise RuntimeError("Smoke Resume parity failed")
        event(f"Smoke passed | ROI {len(smoke)} | features {width} | receipt reused {reused}")

    chunks=[]
    resumed=0
    elapsed_new=0.
    new_roi=0
    started=perf_counter()
    torch.cuda.reset_peak_memory_stats()
    total_batches=math.ceil(len(records)/batch)
    saved_utc=None
    with work_progress("Frozen ResNet18 embeddings",total_batches,unit="batch") as tick:
        for offset in range(0,len(records),batch):
            items=records[offset:offset+batch]
            batch_index=offset//batch
            before=perf_counter()
            values,cached=cached_batch(feature_dir,batch_index,keys[offset:offset+len(items)],width,
                                     lambda:extract_batch(items,images,model,config["crop"]))
            receipt=feature_dir/f"batch-{batch_index:05d}.json"
            stamp=datetime.fromtimestamp(receipt.stat().st_mtime,timezone.utc)
            saved_utc=max(stamp,saved_utc) if saved_utc else stamp
            chunks.append(values)
            if cached and not resumed:
                event("Resuming | verified an existing ROI batch receipt")
            resumed+=len(values) if cached else 0
            if not cached:
                new_roi+=len(values)
                elapsed_new+=perf_counter()-before
            completed=min(offset+len(items),len(records))
            eta=(len(records)-completed)*elapsed_new/new_roi if new_roi else None
            tick(roi=f"{completed}/{len(records)}",cached_roi=resumed,next_batch=f"{batch_index+1}/{total_batches}",
                 saved_utc=saved_utc.isoformat(timespec="seconds"),
                 eta_s=f"{eta:.1f}" if eta is not None else "unknown",
                 finish_utc=(datetime.now(timezone.utc)+timedelta(seconds=eta)).isoformat(timespec="seconds")
                 if eta is not None else "unknown")
    event(f"Verified ROI batches {total_batches}/{total_batches} | reused ROI {resumed} | "
          f"latest receipt UTC {saved_utc.isoformat(timespec='seconds') if saved_utc else 'unavailable'}")
    members=sorted([feature_dir/"index.json",*feature_dir.glob("batch-*.json"),*feature_dir.glob("batch-*.npy")])
    if len(members)!=2*len(chunks)+1:
        raise ValueError("Unexpected cache members")
    identity={"index_sha256":sha256(feature_dir/"index.json"),"run_sha256":sha256(run/"run-manifest.json"),
              "rows":len(records),"features":width,
              "files":{p.name:sha256(p) for p in members}}
    immutable(feature_dir/"manifest.json",identity)
    return np.concatenate(chunks),{"wall_seconds_this_invocation":perf_counter()-started,"new_roi":new_roi,
                                   "reused_roi":resumed,"new_batch_seconds":elapsed_new,
                                   "peak_cuda_bytes":torch.cuda.max_memory_allocated()}


def candidate_metrics(y,p,*,include_roc=False):
    from sklearn.metrics import precision_recall_curve, roc_curve

    if not any(y) or all(y):
        return {"positive":int(sum(y)),"negative":int(len(y)-sum(y)),"ap":None}
    precision,recall,_=precision_recall_curve(y,p)
    checkpoints=np.linspace(0,1,101)
    report={"positive":int(sum(y)),"negative":int(len(y)-sum(y)),
            "ap":average_precision_score(y,p),"roc_auc":roc_auc_score(y,p),
            "precision_at_strict_050":float(np.mean(y[p>.50])) if (p>.50).any() else None,
            "recall_at_strict_050":float(sum(y[p>.50])/sum(y)),
            "pr_curve_recall_grid":checkpoints.tolist(),
            "pr_curve_precision_envelope":[float(max(precision[recall>=r],default=0.)) for r in checkpoints]}
    if include_roc:
        false_positive,true_positive,_=roc_curve(y,p)
        report.update(roc_fpr=false_positive.tolist(),roc_tpr=true_positive.tolist())
    return report


def budget(y,p,background,fraction,weights=None,small=None):
    """Observed PR diagnostic; a dev-derived score cutoff is never exported as a policy."""
    weights=np.ones(len(y),dtype=int) if weights is None else weights
    indices=np.flatnonzero(background & (weights>0))
    n=int(weights[indices].sum())
    positives=int(weights[y].sum())
    if not n or not positives:
        return None
    indices=indices[np.argsort(-p[indices],kind="stable")]
    allowed=math.floor(fraction*n)
    bound=p[indices[np.searchsorted(np.cumsum(weights[indices]),allowed,side="right")]]
    accepted=p>bound
    return {"hits":int(weights[y & accepted].sum()),"true_positives":positives,
            "recall":float(weights[y & accepted].sum()/positives),
            "background_fp":int(weights[background & accepted].sum()),"background_budget":allowed,
            "small_hits":int(weights[y & accepted & small].sum()) if small is not None else None}


def recall_budget(y,p,background,fraction):
    scores=np.sort(p[y])[::-1]
    if not len(scores):
        return None
    bound=scores[math.ceil(fraction*len(scores))-1]
    return {"hits":int(sum(y & (p>=bound))),"background_fp":int(sum(background & (p>=bound))),
            "true_positives":len(scores)}


def compare_bootstrap(data, rows, scores, gate):
    labels=np.asarray([r["tp"] for r in data],dtype=bool)
    high=np.asarray([r["high_iou_tp"] for r in data],dtype=bool)
    raw=np.asarray([r["box"][0] for r in data])
    lo,hi=gate["low_confidence"]
    low=(raw>lo)&(raw<=hi)
    bg=np.asarray([r["kind"]=="Background" for r in data])
    indices=np.asarray([r["image"] for r in data])
    members=[np.asarray([i for i,row in enumerate(rows) if row["group"]==g])
             for g in sorted({r["group"] for r in rows})]
    rng=np.random.default_rng(42)
    differences=defaultdict(list)
    with work_progress("Paired patient-level percentile bootstrap",gate["bootstrap_draws"],unit="draw") as tick:
        for _ in range(gate["bootstrap_draws"]):
            draw=np.concatenate([rng.choice(group,size=len(group),replace=True) for group in members])
            weights=np.bincount(draw,minlength=len(rows))[indices]
            for name,y in (("candidate_ap",labels),("high_iou_ap",high)):
                if weights[y].sum() and weights[~y].sum():
                    a,b=(average_precision_score(y,scores[k],sample_weight=weights) for k in ("A","B"))
                    differences[name].append(b-a)
            if low.any():
                a,b=(budget(labels[low],scores[k][low],bg[low],gate["primary_fpr"],weights[low]) for k in ("A","B"))
                if a and b:
                    differences["low_confidence_budget_recall"].append(b["recall"]-a["recall"])
            tick()
    return {k:{"valid_draws":len(v),"ci95":np.quantile(v,[.025,.975]).tolist()} for k,v in differences.items()}


def detection(rows,scores,cuts,policy):
    outputs=[]
    hits=set()
    selected={}
    with work_progress("Fixed Pilot postprocess and assignment",len(rows),unit="image") as tick:
        cursor=0
        for i,row in enumerate(rows):
            boxes=row["predictions"]
            ranked=[[s,0,*box] for s,*box in rescore([[b[0],*b[2:]] for b in boxes],
                                         scores[cursor:cursor+len(boxes)],policy["pilot_blend"])]
            cursor+=len(boxes)
            kept,_=linear_trace(ranked,policy["entry_strict_gt"],policy["final_strict_gt"],policy["linear_iou_strict_gt"])
            assignments,_=classify(kept,row["gt"])
            hits.update((i,g,size_index(row["gt"][g],cuts)) for g in assignments)
            selected[i]=[j for j,_ in kept]
            outputs.append(kept)
            tick()
    if cursor!=len(scores):
        raise ValueError("Detection score alignment differs")
    return (metrics(rows,outputs,{"final_confidence_strict_gt":policy["final_strict_gt"]},cuts,"RSNA-style dev"),
            hits,selected)


def cpu_evaluate(rows,fit,dev,embed,config,cuts,run):
    started=perf_counter()
    features=lambda items:np.asarray([r["features"] for r in items])
    target=np.asarray([r["tp"] for r in dev],dtype=bool)
    high=np.asarray([r["high_iou_tp"] for r in dev],dtype=bool)
    small=np.asarray([r["small"] for r in dev],dtype=bool)
    bg=np.asarray([r["kind"]=="Background" for r in dev])
    raw=np.asarray([r["box"][0] for r in dev])
    gate=config["pilot_gate"]
    low=(raw>gate["low_confidence"][0])&(raw<=gate["low_confidence"][1])
    xf,xd=features(fit),features(dev)
    # Use one numeric contract for all LR arms and the serialized scorer.
    rf,rd=embed[:len(fit)].astype(np.float64),embed[len(fit):].astype(np.float64)
    names=list(FEATURES)
    roi_names=[f"roi_{i}" for i in range(rd.shape[1])]
    arms={"A":(xf,xd,names),"B":(np.column_stack((xf,rf)),np.column_stack((xd,rd)),names+roi_names),
          "C":(rf,rd,roi_names)}
    scores,report,assignments,selected={},{},{},{}
    policy=read(REPO/"configs/E7-pilot.json")["quality"]
    with work_progress("Train-only LR arms",len(arms),unit="arm") as tick:
        for name,(x,d,cols) in arms.items():
            clf=fit_classifier(x,[r["tp"] for r in fit],c=1.)
            score=clf.predict_proba(d)[:,1]
            artifact=model_json(clf,cols)
            verify_model_scores(artifact,d,score)
            immutable(run/f"lr-{name}.json",artifact)
            scores[name]=score
            det,assignments[name],selected[name]=detection(rows["quality_dev"],score,cuts,policy)
            target_groups={}
            category={k:np.asarray([r["kind"]==k for r in dev]) for k in ("Background","Duplicate","Localization","Other")}
            false_groups={**category,"Background_Normal":bg & np.asarray(
                [rows["quality_dev"][r["image"]]["group"]=="Normal" for r in dev])}
            false_groups["Background_NotNormal"]=bg & ~false_groups["Background_Normal"]
            for group,mask in false_groups.items():
                target_groups[group]=candidate_metrics(target[mask|target],score[mask|target])
            for label,mask in (("low",low),("floor_to_005",raw<=.05),("above_010",raw>.10),
                               ("Small_GT_or_background",small|bg)):
                target_groups[label]=candidate_metrics(target[mask],score[mask])
            areas=np.asarray([r["box"][4]*r["box"][5] for r in dev])
            for label,mask in (("Small_box",areas<=cuts[0]),("Medium_box",(areas>cuts[0])&(areas<=cuts[1])),
                               ("Large_box",areas>cuts[1])):
                target_groups[label]=candidate_metrics(target[mask],score[mask])
            report[name]={"candidate":candidate_metrics(target,score,include_roc=True),"high_iou":candidate_metrics(high,score),
                "subgroups":target_groups,"geometric_iou_ap":{f"{t:.2f}":candidate_metrics(
                    np.asarray([r["iou"]>t for r in dev]),score)["ap"] for t in (.4,.45,.5,.55,.6,.65,.7,.75)},
                "low_confidence_budget":{str(rate):budget(target[low],score[low],bg[low],rate,small=small[low])
                                         for rate in gate["background_fpr"]},
                "low_confidence_recall_controls":{str(f):recall_budget(target[low],score[low],bg[low],f) for f in (.8,.9)},
                "actual_detection":det,"serialized_lr_sha256":sha256(run/f"lr-{name}.json")}
            tick(arm=name)

    stats=compare_bootstrap(dev,rows["quality_dev"],scores,gate)
    a,b=report["A"],report["B"]
    rate=str(gate["primary_fpr"])
    low_a,low_b=(report[k]["low_confidence_budget"][rate] for k in ("A","B"))
    delta=b["candidate"]["ap"]-a["candidate"]["ap"]
    high_delta=(b["high_iou"]["ap"]-a["high_iou"]["ap"]
                if a["high_iou"]["ap"] is not None else None)
    enough=(sum(target&low)>=gate["low_positive_min"] and sum(bg&low)>=gate["low_background_min"] and
            sum(small&low)>=gate["low_small_positive_min"])
    positive_ci=lambda k: stats.get(k,{}).get("valid_draws",0)>=.95*gate["bootstrap_draws"] and stats[k]["ci95"][0]>0
    low_improved=bool(enough and low_a and low_b and low_b["recall"]>low_a["recall"])
    recall_safe=(a["actual_detection"]["recall"]-b["actual_detection"]["recall"]<=gate["max_overall_recall_drop"]
                 and a["actual_detection"]["size"]["Small"]["recall"]-b["actual_detection"]["size"]["Small"]["recall"]
                 <=gate["max_small_recall_drop"])
    path_a=delta>=gate["candidate_ap_gain"] and positive_ci("candidate_ap") and low_improved
    path_b_low=bool(low_improved and low_b["hits"]-low_a["hits"]>=gate["low_rescue_min_gain"] and
                    low_b["recall"]-low_a["recall"]>=gate["low_rescue_min_rate_gain"] and
                    positive_ci("low_confidence_budget_recall"))
    path_b_iou=(high_delta is not None and sum(high)>=gate["high_iou_positive_min"] and high_delta>=gate["high_iou_ap_gain"] and
                positive_ci("high_iou_ap") and delta>=-gate["max_candidate_ap_drop"])
    go=recall_safe and (path_a or path_b_low or path_b_iou)
    state=("PILOT_GO" if go else "RESEARCH_VALUE" if delta>0 or (high_delta or 0)>0 or low_improved else
           "INDETERMINATE_SMALL_SUBGROUP" if not enough and sum(high)<gate["high_iou_positive_min"] else "PILOT_NO_GO")
    changes={}
    for arm in ("B","C"):
        a_set,b_set=assignments["A"],assignments[arm]
        changes[arm]={"gt_gained":len(b_set-a_set),"gt_lost":len(a_set-b_set),
            "gained_by_size":{size:sum(s==i for _,_,s in b_set-a_set) for i,size in enumerate(SIZES)},
            "lost_by_size":{size:sum(s==i for _,_,s in a_set-b_set) for i,size in enumerate(SIZES)},
            "selected_set_changed_images":sum(set(ids)!=set(selected[arm][i]) for i,ids in selected["A"].items()),
            "selected_order_changed_images":sum(ids!=selected[arm][i] for i,ids in selected["A"].items())}
    return {"decision":state,"path_a":bool(path_a),"path_b_low":bool(path_b_low),"path_b_iou":bool(path_b_iou),
            "recall_guard":bool(recall_safe),"low_subgroup_sufficient":bool(enough),"candidate_ap_delta":delta,
            "high_iou_ap_delta":high_delta,"low_positive":int(sum(target&low)),
            "low_small_positive":int(sum(small&low)),"low_background":int(sum(bg&low)),
            "fit":len(fit),"dev":len(dev),"dev_images":len(rows["quality_dev"]),
            "arms":report,"bootstrap":stats,"changes_vs_A":changes,
            "wall_seconds":perf_counter()-started}


def run(args):
    config=read(CONFIG)
    cuts=read(REPO/"results/E7/round1/calibration.json")["protocol"]["gt_size_cutoffs"]
    if args.run.name!=config["run_id"] or not args.run.resolve().is_relative_to(
            (args.project/"E6/roi-quality").resolve()):
        raise ValueError("Use the assigned private Drive run directory E6/roi-quality/e6-roi-quality-pilot-v1")
    with work_progress("ROI source preflight" if args.action=="preflight" else "ROI Pilot",
                       2 if args.action=="preflight" else 5,unit="stage") as tick:
        rows,original,historical,hashes,roles_hash,cache_sha=load_inputs(args.project,args.evidence)
        tick()
        records={role:quality_records(rows[role],cuts,role) for role in ROLES}
        parity=verify_baseline(records,original,historical,config["historical_ap_tolerance"])
        tick()
        if args.action=="preflight":
            print(json.dumps({"status":"SOURCE_AND_BASELINE_PASS","baseline":parity,"sources":hashes}),flush=True)
            return
        args.work.mkdir(parents=True,exist_ok=True)
        args.run.mkdir(parents=True,exist_ok=True)
        event(resources(args.work))
        event(f"Drive {resources(args.run)}")
        weights=official_weights(args.weights,config["encoder"])
        model,runtime=encoder(weights,config["encoder"])
        tool_manifest=REPO/"tool-manifest.json"
        runtime.update({p:version(p) for p in ("numpy","scikit-learn","Pillow")})
        immutable(args.run/"run-manifest.json",{"run_id":config["run_id"],"config_sha256":sha256(CONFIG),
                  "code_sha256":sha256(Path(__file__)),"evidence_sha256":sha256(args.evidence),
                  "tool_manifest_sha256":sha256(tool_manifest) if tool_manifest.is_file() else None,
                  "roles_sha256":roles_hash,"cache_zip_sha256":cache_sha,"sources":hashes,
                  "baseline":parity,"encoder":config["encoder"],"runtime":runtime})
        indices=selected_fit(records["quality_fit"],config["seed"],config["fit_negative_limit"])
        fit=[records["quality_fit"][i] for i in indices]
        dev=records["quality_dev"]
        combined=fit+dev
        images=stage_images(args.project,args.work,[r["key"][1] for r in combined],cache_sha)
        tick()
        features,timing=extract_all(combined,images,model,args.run,config)
        tick()
        summary=args.run/"summary.json"
        result_identity={"run_sha256":sha256(args.run/"run-manifest.json"),
                         "features_sha256":sha256(args.run/"features/manifest.json")}
        if (args.run/"result-manifest.json").exists():
            if not verified_receipt(args.run,"result-manifest.json",result_identity,
                                    ["summary.json","lr-A.json","lr-B.json","lr-C.json"]):
                raise ValueError("Committed CPU result failed verification")
            event(f"Verified existing CPU results | {read(summary)['decision']}")
        else:
            from src.analysis import publish_receipt
            result=cpu_evaluate(rows,fit,dev,features,config,cuts,args.run)
            write_json(summary,{"run_id":config["run_id"],"baseline":parity,"config":config,
                               "feature_invocation":timing,**result})
            publish_receipt(args.run,"result-manifest.json",
                            [summary,*(args.run/f"lr-{k}.json" for k in ("A","B","C"))],result_identity)
            event(f"ROI train-only pilot decision | {result['decision']}")
        tick()


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action",choices=("preflight","run"))
    for name in ("project","evidence","run","work","weights"):
        parser.add_argument("--"+name,type=Path,required=True)
    run(parser.parse_args())
