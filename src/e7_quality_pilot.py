"""Colab runner for the single-detector, Train-only E7 quality pilot."""

import argparse
import csv
import json
import shutil
from collections import Counter
from importlib.metadata import version
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter
from urllib.request import urlopen
from zipfile import ZIP_DEFLATED, ZipFile

from .analysis import publish_receipt, prediction_evidence, read_csv, read_json, read_predictions, verified_receipt
from .dataset import atomic_output, copy_progress, inspect_cache, require_ssd, sha256, write_json
from .e1 import REPO, cache_paths, layout
from .e5_holdout import diagnose
from .e7_learned_quality import (CONFIG as PREP_CONFIG, FEATURES, assignment_labels,
                                 candidate_features, fit_classifier, prepare, rescore)
from .progress import event, stage, work_progress
from .rsna_reference import overlap
from .s1_localization import describe
from .s2_scaling import SIZES, size_index

CONFIG = REPO / "configs/E7-pilot.json"
SIZE_SOURCE = REPO / "results/E7/round1/calibration.json"
VERSION_FILES = (CONFIG, PREP_CONFIG, SIZE_SOURCE, REPO/"requirements.txt", Path(__file__),
                 REPO/"src/e7_learned_quality.py", REPO/"src/analysis.py",
                 REPO/"src/run.py", REPO/"src/dataset.py", REPO/"src/e5_holdout.py",
                 REPO/"results/E7/round2/soft_nms_last.py")


class PauseTraining(RuntimeError):
    """Intentional pause at an epoch boundary or budget stop."""


def numpy_ap_compat(np=None):
    """Restore the removed integration alias only in the Pilot process."""
    if np is None:
        import numpy as np

    if not hasattr(np, "trapz"):
        if not callable(getattr(np, "trapezoid", None)):
            raise RuntimeError("Pilot needs NumPy trapz or trapezoid for Ultralytics AP")
        np.trapz = np.trapezoid
    return {"numpy": np.__version__,
            "ap_integration": "trapezoid_alias" if np.trapz is getattr(np, "trapezoid", None) else "native_trapz"}


def immutable(path, data):
    if path.exists():
        if read_json(path) != data:
            raise ValueError(f"Existing receipt differs: {path.name}; use a new runtime, not a new training arm")
    else:
        write_json(path, data)


def copy_atomic(source, destination):
    with atomic_output(destination) as pending:
        shutil.copyfile(source, pending)
        if sha256(source) != sha256(pending):
            raise ValueError("Checkpoint copy digest differs")


def initialized(project, config):
    spec = config["initial_weights"]
    if not spec["sha256"]:
        raise ValueError("Official initial weights SHA-256 has not been pinned")
    path = project/"E7/learned-quality/initialization/yolov8n-coco-v8.3.0.pt"
    if not path.exists():
        with atomic_output(path) as pending:
            with urlopen(spec["url"], timeout=60) as source, pending.open("wb") as destination:
                shutil.copyfileobj(source, destination)
            if pending.stat().st_size != spec["bytes"] or sha256(pending) != spec["sha256"]:
                raise ValueError("Official YOLOv8n download failed verification")
    if path.stat().st_size != spec["bytes"] or sha256(path) != spec["sha256"]:
        raise ValueError(f"Wrong or damaged initialization at {path}")
    return path


def prepare_run(project, run, config):
    if run.name != config["run_id"] or run.resolve().parent != (project/"E7/learned-quality").resolve():
        raise ValueError("Use the fixed private Pilot Run ID under E7/learned-quality")
    plan = prepare(project, run/"pilot_plan")
    if plan["role_sizes"] != config["role_sizes"]:
        raise ValueError("Unexpected Train-only role sizes")
    base = {"protocol":config["run_id"], "plan_sha256":sha256(run/"pilot_plan/plan_receipt.json"),
            "inputs":plan["source_csv_sha256"],
            "files":{str(p.relative_to(REPO)):sha256(p) for p in VERSION_FILES}}
    immutable(run/"pilot_protocol.json", base)
    return read_json(run/"pilot_plan/private_roles.json"), base


def stage_train_cache(project, work):
    """Extract only original Train members, never stage formal Validation."""
    archive, sidecar = cache_paths(project)
    _, split = layout(project)
    groups, provenance, sizes = inspect_cache(archive, sidecar, split)
    selected = sorted(f"{kind}/train/{pid}.{suffix}" for pid in groups["train"]
                      for kind,suffix in (("images","png"),("labels","txt")))
    target = work/"stage2-train"
    if target.exists():
        if read_json(target/"provenance.json") != provenance or any(
            not (target/name).is_file() or (target/name).stat().st_size != sizes[name] for name in selected
        ):
            raise ValueError("Existing SSD cache is incomplete or has different provenance")
        return target, provenance
    work.mkdir(parents=True, exist_ok=True)
    require_ssd(work, archive.stat().st_size + sum(sizes[n]+4096 for n in selected) + 2**30)
    with TemporaryDirectory(dir=work) as temp, stage("SSD Train staging", f"{len(selected)} members"):
        temp = Path(temp)
        local = temp/"dataset.zip"
        copy_progress(archive, local, "Drive to SSD")
        if sha256(local, show_progress=True) != provenance["zip_sha256"]:
            raise ValueError("Stage 2 cache ZIP SHA-256 differs")
        extracted = temp/"stage2-train"
        with ZipFile(local) as bundle, work_progress("Train images and labels",len(selected),unit="file") as tick:
            for name in selected:
                path = extracted/name
                path.parent.mkdir(parents=True, exist_ok=True)
                with bundle.open(name) as source, path.open("xb") as destination:
                    shutil.copyfileobj(source, destination)
                tick()
        write_json(extracted/"provenance.json",provenance)
        extracted.rename(target)
    return target, provenance


def dataset_yaml(work, data, fit, dev, name):
    import yaml
    if set(fit) & set(dev) or any(not p or Path(p).name != p for p in [*fit,*dev]):
        raise ValueError("Invalid detector role paths")
    work.mkdir(parents=True,exist_ok=True)
    values = {"path":str(work),"names":{0:"opacity"}}
    for key, ids in (("train",fit),("val",dev)):
        file = work/f"{name}-{key}.txt"
        file.write_text("".join(str(data/"images/train"/f"{pid}.png")+"\n" for pid in ids),encoding="utf-8")
        values[key] = str(file)
    yaml_path = work/f"{name}.yaml"
    yaml_path.write_text(yaml.safe_dump(values),encoding="utf-8")
    return yaml_path


def cuda_runtime(config):
    import torch
    if version("ultralytics") != config["ultralytics"] or not torch.cuda.is_available():
        raise RuntimeError("Use pinned Ultralytics 8.3.40 and a CUDA Colab runtime")
    free, _ = torch.cuda.mem_get_info()
    if free < 7*2**30:
        raise RuntimeError("Less than 7 GiB free VRAM. Stop and report; keep the fixed batch size.")
    return {"gpu":torch.cuda.get_device_name(0), "cuda":torch.version.cuda,
            "torch":str(torch.__version__), "ultralytics":version("ultralytics"), **numpy_ap_compat()}


def checkpoints(folder, key):
    history = []
    for receipt in sorted(folder.glob("epoch-*.json")):
        record = read_json(receipt)
        weight = folder/f"epoch-{record['epoch']:02d}.pt"
        if (record["epoch"] != len(history)+1 or record["key"] != key
                or not weight.is_file() or sha256(weight) != record["sha256"]):
            raise ValueError("Checkpoint sequence or hash differs; stop and preserve the files")
        history.append(record)
    return history


def train_detector(run, work, data, fit, dev, initial, config, identity, *, smoke=False):
    import torch
    from ultralytics.models.yolo.detect import DetectionTrainer

    class PilotTrainer(DetectionTrainer):
        def final_eval(self):
            # Epoch metrics already consume only detector-dev; selection uses our immutable snapshots.
            return None

    name = "smoke" if smoke else "detector"
    folder = run/name
    folder.mkdir(parents=True,exist_ok=True)
    epochs = config["smoke"]["epochs"] if smoke else config["train"]["epochs"]
    yaml = dataset_yaml(work,data,fit,dev,name)
    key = {**identity, "initial_sha256":sha256(initial),"runtime":cuda_runtime(config),
           "epochs":epochs,"fit":len(fit),"dev":len(dev)}
    immutable(folder/"training_settings.json",key)
    history = checkpoints(folder,key)
    metric = config["quality"]["detector_dev_metric"]
    if len(history)>epochs:
        raise ValueError("Checkpoint count exceeds the frozen epoch budget")
    resume_from = len(history)
    if resume_from < epochs:
        options = {**config["train"],"epochs":epochs,"data":str(yaml),"model":str(initial),
                   "project":str(work/"ultralytics"),"name":name,"exist_ok":True}
        if history:
            weight = folder/f"epoch-{resume_from:02d}.pt"
            options["model"] = options["resume"] = str(weight)
        trainer = PilotTrainer(overrides=options)
        started = perf_counter()
        deposited = sum(r["seconds"] for r in history)
        epoch_start = started
        train_start = val_start = started
        train_seconds = val_seconds = 0
        torch.cuda.reset_peak_memory_stats()

        def check_loaders(t):
            actual = int(t.start_epoch)
            if actual != resume_from or int(t.epochs) != epochs:
                raise ValueError("Trainer epoch/Resume does not match the verified receipt")
            if resume_from and not t.optimizer.state:
                raise ValueError("Resume did not restore the optimizer state")
            for loader, expected in ((t.train_loader,fit),(t.test_loader,dev)):
                seen = [Path(p).stem for p in loader.dataset.im_files]
                if set(seen) != set(expected) or len(seen) != len(expected):
                    raise ValueError("Trainer image membership differs from its exact allowed role")
            event(f"{name}: verified Trainer loaders and start_epoch={actual}")

        def train_begin(_):
            nonlocal train_start
            train_start = perf_counter()

        def train_complete(_):
            nonlocal train_seconds
            train_seconds = perf_counter()-train_start

        def val_begin(_):
            nonlocal val_start
            val_start = perf_counter()

        def val_complete(_):
            nonlocal val_seconds
            val_seconds = perf_counter()-val_start

        def check_live_budget(t):
            elapsed = deposited + perf_counter()-started
            if not smoke and elapsed > config["gpu_budget_seconds"]:
                immutable(folder/"budget_stop.json",{"epoch":int(t.epoch),"elapsed_seconds":elapsed})
                raise PauseTraining("90 minute detector budget reached; last complete epoch preserved")

        def save(t):
            nonlocal epoch_start
            epoch = int(t.epoch)+1
            seconds = perf_counter()-epoch_start
            score = float(t.metrics[metric])
            if epoch != len(history)+1 or not 0 <= score <= 1:
                raise ValueError("Unexpected epoch/checkpoint metric")
            dest = folder/f"epoch-{epoch:02d}.pt"
            if dest.exists() and (folder/f"epoch-{epoch:02d}.json").exists():
                raise FileExistsError("Preserve the committed epoch")
            copy_atomic(t.last,dest)
            record = {"key":key,"epoch":epoch,"sha256":sha256(dest),"map50_95":score,
                      "seconds":seconds,"train_seconds":train_seconds,"val_seconds":val_seconds,
                      "resume_start_epoch":resume_from,
                      "peak_bytes":torch.cuda.max_memory_allocated()}
            write_json(folder/f"epoch-{epoch:02d}.json",record)
            history.append(record)
            estimated = deposited + perf_counter()-started + seconds*(epochs-epoch)
            event(f"{name}: saved epoch {epoch}/{epochs}, mAP50-95={score:.5f}, "
                  f"ETA={seconds*(epochs-epoch)/60:.1f} min")
            epoch_start = perf_counter()
            if smoke and epoch == 1:
                raise PauseTraining("Smoke interrupted after the first verified checkpoint")
            if not smoke and epoch < epochs and estimated > config["gpu_budget_seconds"]:
                immutable(folder/"budget_stop.json",{"epoch":epoch,"estimated_seconds":estimated})
                raise PauseTraining("Pilot ETA exceeds 90 minutes; stop without expanding resources")

        if (folder/"budget_stop.json").exists():
            raise RuntimeError("Budget stop recorded; report it instead of resuming")
        trainer.add_callback("on_train_start",check_loaders)
        trainer.add_callback("on_train_epoch_start",train_begin)
        trainer.add_callback("on_train_batch_end",check_live_budget)
        trainer.add_callback("on_train_epoch_end",train_complete)
        trainer.add_callback("on_val_start",val_begin)
        trainer.add_callback("on_val_end",val_complete)
        trainer.add_callback("on_model_save",save)
        trainer.train()
    best = max(history,key=lambda r:(r["map50_95"],-r["epoch"]))
    weight = folder/f"epoch-{best['epoch']:02d}.pt"
    summary = {"selected_epoch":best["epoch"],"checkpoint_sha256":sha256(weight),
               "epochs":len(history),"epoch_metrics":[{k:v for k,v in r.items() if k!="key"} for r in history],
               "trained_seconds":sum(r["seconds"] for r in history),
               "runtime":key["runtime"],"selected_by":"highest detector-dev mAP50-95, earliest tie"}
    immutable(folder/"trained.json",summary)
    return weight, summary


def train_metadata(project, allowed):
    _, split = layout(project)
    rows = {r["patientId"]:r for r in read_csv(split/"train_split.csv") if r["patientId"] in allowed}
    gt = {p:[] for p in rows}
    with (project/"stage_2/stage_2_train_labels.csv").open(encoding="utf-8-sig",newline="") as stream:
        for r in csv.DictReader(stream):
            if r["patientId"] not in rows or r["Target"] != "1":
                continue
            x,y,w,h = (float(r[k]) for k in ("x","y","width","height"))
            if not (0 <= x < x+w <= 1024 and 0 <= y < y+h <= 1024):
                raise ValueError("Invalid original Train ground truth geometry")
            gt[r["patientId"]].append([x,y,w,h])
    if set(rows) != set(allowed) or any(bool(gt[p]) != (r["Target"]=="1") for p,r in rows.items()):
        raise ValueError("Train labels disagree with the verified role")
    return {p:(r["class"],gt[p]) for p,r in rows.items()}


def smoke_sample(ids, metadata, count):
    from collections import defaultdict
    groups = defaultdict(list)
    for pid in ids:
        groups[metadata[pid][0]].append(pid)
    order = sorted(groups)
    if len(order) != 3:
        raise ValueError("Smoke needs all three Train groups")
    return [groups[order[i%3]][i//3] for i in range(count)]


def infer(data, weight, metadata, config):
    from ultralytics import YOLO
    detector = YOLO(str(weight))

    def predict(ids):
        paths = [str(data/"images/train"/f"{p}.png") for p in ids]
        args = config["prediction"]
        results = detector.predict(paths, imgsz=args["imgsz"], batch=args["batch"], device=0,
                                  conf=args["floor"], iou=args["nms_iou"], max_det=args["max_det"],
                                  half=args["half"], verbose=False)
        rows = []
        for pid, result in zip(ids, results, strict=True):
            if Path(result.path).stem != pid or tuple(result.orig_shape) != (512,512):
                raise ValueError("Unexpected prediction order or source size")
            boxes = []
            for (x1,y1,x2,y2), score, cls in zip(result.boxes.xyxy.cpu().tolist(),
                    result.boxes.conf.cpu().tolist(),result.boxes.cls.cpu().tolist(),strict=True):
                if x2 <= x1 or y2 <= y1:
                    continue
                if cls != 0 or not (0<=x1<x2<=512 and 0<=y1<y2<=512 and args["floor"]<=score<=1):
                    raise ValueError("Invalid predictor coordinate, class or confidence")
                boxes.append([score,0,2*x1,2*y1,2*(x2-x1),2*(y2-y1)])
            group, gt = metadata[pid]
            rows.append({"patientId":pid,"group":group,"gt":gt,"predictions":boxes})
        return rows

    return predict


def smoke(run, work, data, roles, initial, config, identity, project):
    folder = run/"smoke"
    if (folder/"smoke_pass.json").exists():
        if not verified_receipt(folder,"smoke_manifest.json",identity,["smoke_pass.json","trained.json"]):
            raise ValueError("Existing Smoke receipt failed verification")
        event("GPU Smoke already verified")
        return
    meta = train_metadata(project,set(roles["detector_fit"]+roles["detector_dev"]))
    fit = smoke_sample(roles["detector_fit"],meta,config["smoke"]["fit"])
    dev = smoke_sample(roles["detector_dev"],meta,config["smoke"]["dev"])
    try:
        weight, stats = train_detector(run,work,data,fit,dev,initial,config,identity,smoke=True)
    except PauseTraining:
        event("Smoke: first epoch persisted; exercising real optimizer/epoch resume")
        weight, stats = train_detector(run,work,data,fit,dev,initial,config,identity,smoke=True)
    predict = infer(data,weight,meta,config)
    predict(dev[:16])
    started = perf_counter()
    rows = predict(dev[16:32])
    if len(rows) != 16 or not any(r["gt"] for r in rows):
        raise ValueError("Smoke inference did not produce aligned source rows and GT")
    for r in rows:
        candidate_features([[b[0],*b[2:]] for b in r["predictions"]],1024,1024)
    second = stats["epoch_metrics"][-1]
    if second["resume_start_epoch"] != 1:
        raise ValueError("Smoke needs a verified resume from epoch one")
    inference_seconds = perf_counter()-started
    eta = config["train"]["epochs"]*(second["train_seconds"]*len(roles["detector_fit"])/len(fit)
          + second["val_seconds"]*len(roles["detector_dev"])/len(dev))
    eta += inference_seconds*(len(roles["quality_fit"])+len(roles["quality_dev"]))/len(rows)
    event(f"Smoke: rough full-pipeline extrapolation {eta/60:.1f} min; not a full-run benchmark")
    write_json(folder/"smoke_pass.json",{"status":"PASS","resume_start_epoch_verified":1,
               "smoke_detector_seconds":stats["trained_seconds"],"inference_seconds":inference_seconds,
               "rough_extrapolated_seconds":eta,"budget_clear":eta<=config["gpu_budget_seconds"],
               "formal_eta_scope":"small sample extrapolation; full epoch ETA independently checks the frozen stop"})
    publish_receipt(folder,"smoke_manifest.json",[folder/"smoke_pass.json",folder/"trained.json"],identity)


def current_detector(run):
    folder = run/"detector"
    stats = read_json(folder/"trained.json")
    if stats["epochs"] != 5:
        raise ValueError("Formal detector training did not complete the five frozen epochs")
    weight = folder/f"epoch-{stats['selected_epoch']:02d}.pt"
    if sha256(weight) != stats["checkpoint_sha256"]:
        raise ValueError("Selected detector checkpoint differs")
    return weight, stats


def generate(project, run, data, roles, config, identity):
    weight, stats = current_detector(run)
    allowed = set(roles["quality_fit"]+roles["quality_dev"])
    if allowed & set(roles["detector_fit"]+roles["detector_dev"]):
        raise ValueError("Detector-unseen isolation violated")
    meta = train_metadata(project,allowed)
    runtime = cuda_runtime(config)
    predict = None
    invocation_start = perf_counter()
    timing = run/"candidate_gpu_budget.json"
    timing_key = {"checkpoint_sha256":stats["checkpoint_sha256"],"identity":identity,"runtime":runtime}
    if timing.is_file():
        previous = read_json(timing)
        if previous["key"] != timing_key:
            raise ValueError("Candidate Resume environment or budget record changed")
        carried = previous["seconds"]
    else:
        carried = 0.0

    def guarded_predict(ids):
        nonlocal predict
        elapsed = carried + perf_counter()-invocation_start
        if stats["trained_seconds"] + elapsed > config["gpu_budget_seconds"]:
            write_json(timing,{"key":timing_key,"seconds":elapsed})
            raise RuntimeError("Combined Pilot GPU budget reached. Keep existing batch receipts and report.")
        if predict is None:
            predict = infer(data,weight,meta,config)
        rows = predict(ids)
        write_json(timing,{"key":timing_key,"seconds":carried+perf_counter()-invocation_start})
        return rows
    for name in ("quality_fit","quality_dev"):
        started = perf_counter()
        folder = run/name
        settings = {**identity,"roles_sha256":identity["plan_sha256"],"role":name,
                    "checkpoint_sha256":stats["checkpoint_sha256"],"inference":config["prediction"],
                    "coordinates":"1024px XYWH","runtime":runtime}
        expected = ["predictions.jsonl"]
        if (folder/"predictions_manifest.json").exists() and not verified_receipt(
                folder,"predictions_manifest.json",settings,expected):
            raise ValueError("Committed candidate receipt differs")
        # Committed shards are immutable; only a crash before shard publication may be replayed.
        shards = folder/"prediction_batches"
        for marker in shards.glob("*.json"):
            if not verified_receipt(shards,marker.name,settings,[marker.with_suffix(".jsonl").name]):
                raise ValueError("Committed batch failed Resume verification")
        prediction_evidence(folder,roles[name],settings,guarded_predict)
        if not (folder/"runtime.json").exists():
            write_json(folder/"runtime.json",{"final_invocation_seconds":perf_counter()-started})


def candidate_data(rows, cuts):
    matrix, labels, pairs, confidence, iou, size_gt, covered = [], [], [], [], [], [0]*3, [0]*3
    duplicate = background = 0
    with work_progress("Candidate features and GT labels",len(rows),unit="image") as tick:
        for row in rows:
            boxes = [[b[0],*b[2:]] for b in row["predictions"]]
            gt = row["gt"]
            features = candidate_features(boxes,1024,1024)
            assigned = assignment_labels(boxes,gt)
            matrix.extend(features)
            labels.extend(r["tp"] for r in assigned)
            confidence.extend(b[0] for b in boxes)
            iou.extend(r["max_iou"] for r in assigned if r["max_iou"] is not None)
            duplicate += sum(r["duplicate_fp"] for r in assigned)
            background += sum(r["background_fp"] for r in assigned)
            for g in gt:
                group = size_index(g,cuts)
                size_gt[group] += 1
                covered[group] += any(overlap(b[1:],g)>=.50 for b in boxes)
            pairs.append((boxes,gt))
            tick()
    stats = {"images":len(rows),"groups":dict(Counter(r["group"] for r in rows)),
             "candidates":len(labels),"tp":sum(labels),"fp":len(labels)-sum(labels),
             "positive_fraction":sum(labels)/len(labels) if labels else 0,
             "background":background,"duplicate":duplicate,"confidence":describe(confidence),
             "max_iou_on_positive_images":describe(iou),
             "by_size":{name:{"gt":n,"covered":m,"coverage":m/n if n else None}
                        for name,n,m in zip(SIZES,size_gt,covered,strict=True)}}
    return matrix,labels,pairs,stats


def viable(stats, limits, min_small):
    small = stats["by_size"]["Small"]
    return (stats["tp"]>=limits["tp"] and stats["fp"]>=limits["fp"]
            and small["gt"]>=limits["small_gt"] and small["coverage"] is not None
            and small["coverage"]>=min_small)


def classify(labels, scores):
    from sklearn.metrics import average_precision_score, roc_auc_score
    count = sum(p > .50 for p in scores)
    true = sum(y for y,p in zip(labels,scores,strict=True) if p > .50)
    return {"candidate_average_precision":float(average_precision_score(labels,scores)),
            "candidate_roc_auc":float(roc_auc_score(labels,scores)),
            "diagnostic_threshold_strict_gt":.50,"precision":true/count if count else None,
            "recall":true/sum(labels)}


def rank_diagnostics(pairs, labels, scores):
    offset = changed = top1 = images = 0
    for boxes,_ in pairs:
        if not boxes:
            continue
        original = sorted(range(len(boxes)),key=lambda i:(-boxes[i][0],i))
        reported = sorted(range(len(boxes)),key=lambda i:(-scores[offset+i],i))
        images += 1
        changed += original != reported
        top1 += labels[offset+reported[0]]
        offset += len(boxes)
    if offset != len(labels) or offset != len(scores):
        raise ValueError("Rank score inventory differs")
    return {"images_with_candidates":images,"reordered_images_vs_raw":changed,"top1_original_label_tp_images":top1}


def operating_metrics(pairs, scores, cuts, policy, *, quality):
    from results.E7.round2.soft_nms_last import linear_trace
    hits, losses_by_size = set(), Counter()
    fp = dup = bg = cursor = 0
    for i,(boxes,gt) in enumerate(pairs):
        incoming = rescore(boxes,scores[cursor:cursor+len(boxes)],policy["pilot_blend"]) if quality else boxes
        cursor += len(boxes)
        ranked, _ = linear_trace([[b[0],0,*b[1:]] for b in incoming],policy["entry_strict_gt"],
                                 policy["final_strict_gt"],policy["linear_iou_strict_gt"])
        matched, rejected, duplicates, _ = diagnose(ranked,gt)
        hits.update((i,g) for g in matched)
        losses_by_size.update(size_index(g,cuts) for g in gt)
        fp += len(rejected)
        dup += len(duplicates)
        bg += len(rejected) if not gt else 0
    if quality and cursor != len(scores):
        raise ValueError("Candidate quality score inventory differs")
    sizes = Counter(size_index(pairs[i][1][g],cuts) for i,g in hits)
    tp = len(hits)
    return {"tp":tp,"fp":fp,"fn":sum(losses_by_size.values())-tp,
            "precision":tp/(tp+fp) if tp+fp else None,"recall":tp/sum(losses_by_size.values()),
            "small_recall":sizes[0]/losses_by_size[0],"background_fp":bg,"duplicate_fp":dup},hits


def model_json(model, names):
    scaler, classifier = model.steps[0][1],model.steps[1][1]
    if classifier.n_iter_[0] >= classifier.max_iter:
        raise ValueError("Logistic Regression reached the iteration limit")
    return {"features":list(names),"mean":scaler.mean_.tolist(),"scale":scaler.scale_.tolist(),
            "coefficients":classifier.coef_[0].tolist(),"intercept":float(classifier.intercept_[0]),
            "classes":classifier.classes_.tolist(),"iterations":int(classifier.n_iter_[0])}


def verify_model_scores(artifact, matrix, scores):
    import numpy as np
    logits = ((np.asarray(matrix)-artifact["mean"])/artifact["scale"]) @ artifact["coefficients"]
    logits += artifact["intercept"]
    recovered = 1/(1+np.exp(-np.clip(logits,-700,700)))
    if not np.allclose(recovered,scores,atol=1e-12,rtol=0):
        raise ValueError("Serialized coefficients cannot reproduce the inference scores")


def quality_evaluation(run, roles, config, identity):
    from sklearn.metrics import average_precision_score
    started = perf_counter()
    detector, detector_stats = current_detector(run)
    cuts = read_json(SIZE_SOURCE)["protocol"]["gt_size_cutoffs"]
    material = {}
    sources = {}
    for name in ("quality_fit","quality_dev"):
        folder = run/name
        receipt = read_json(folder/"predictions_manifest.json")
        settings = receipt["settings"]
        if (any(settings.get(k)!=v for k,v in identity.items()) or settings["role"]!=name
                or settings["checkpoint_sha256"]!=sha256(detector)
                or settings["inference"]!=config["prediction"]
                or not verified_receipt(folder,"predictions_manifest.json",settings,["predictions.jsonl"])):
            raise ValueError("Unexpected quality archive provenance")
        sources[name] = sha256(folder/"predictions_manifest.json")
        rows = read_predictions(folder/"predictions.jsonl",roles[name])
        material[name] = candidate_data(rows,cuts)
    counts = {name:r[3] for name,r in material.items()}
    availability = {name:viable(summary,config["minimum"][name],config["minimum"]["small_candidate_coverage"])
                    for name,summary in counts.items()}
    base = {"run_id":config["run_id"],"detector":detector_stats,"candidate_manifest_sha256":sources,
            "counts":counts,"availability":availability,"gpu_smoke":read_json(run/"smoke/smoke_pass.json"),
            "candidate_gpu_phase_seconds_at_last_inferred_batch":read_json(run/"candidate_gpu_budget.json")["seconds"],
            "inference_final_invocation_seconds":{name:read_json(run/name/"runtime.json")["final_invocation_seconds"]
                                                  for name in material}}
    out = run/"quality"
    out.mkdir(exist_ok=True)
    if verified_receipt(out,"quality_manifest.json",{**identity,"candidate_manifest_sha256":sources}):
        event("Verified CPU quality output reused")
        return
    if (out/"quality_manifest.json").exists():
        raise ValueError("Existing quality result failed verification")
    results, files = {}, []
    status = "NO_GO_INSUFFICIENT_CANDIDATES"
    if all(availability.values()):
        fit_x,fit_y,_,_ = material["quality_fit"]
        dev_x,dev_y,pairs,_ = material["quality_dev"]
        policy = config["quality"]
        raw = [x[0] for x in dev_x]
        baseline, hits = operating_metrics(pairs,raw,cuts,policy,quality=False)
        results["raw"] = {"classification":classify(dev_y,raw),"operating_point":baseline,
                          "candidate_ranking":rank_diagnostics(pairs,dev_y,raw)}
        for name, n in (("confidence_only",1),("full",len(FEATURES))):
            t0 = perf_counter()
            x_fit,x_dev = ([r[:n] for r in xs] for xs in (fit_x,dev_x))
            model = fit_classifier(x_fit,fit_y,c=policy["c"])
            score = model.predict_proba(x_dev)[:,1]
            artifact = model_json(model,FEATURES[:n])
            verify_model_scores(artifact,x_dev,score)
            path = out/f"{name}.json"
            immutable(path,{**artifact,"fit_archive_sha256":sources["quality_fit"],"config_sha256":sha256(CONFIG)})
            files.append(path)
            op, matched = operating_metrics(pairs,score,cuts,policy,quality=True)
            results[name] = {"classification":classify(dev_y,score),"operating_point":op,
                             "candidate_ranking":rank_diagnostics(pairs,dev_y,score),
                             "gt_gained":len(matched-hits),"gt_lost":len(hits-matched),
                             "seconds":perf_counter()-t0,
                             "model_sha256":sha256(path),"serialized_scores_reproduced":True}
        fitted = results["full"]
        score_change = fitted["classification"]["candidate_average_precision"] - results[
            "confidence_only"]["classification"]["candidate_average_precision"]
        recall_drop = baseline["recall"]-fitted["operating_point"]["recall"]
        small_drop = baseline["small_recall"]-fitted["operating_point"]["small_recall"]
        gate = {"candidate_ap_delta_vs_confidence_only":score_change,"overall_recall_drop":recall_drop,
                "small_recall_drop":small_drop}
        base["gate"] = gate
        if (score_change > policy["candidate_ap_min_delta"] and recall_drop <= policy["overall_recall_max_drop"]
                and small_drop <= policy["small_recall_max_drop"]):
            status = "PASS_TRAIN_ONLY_TRANSFER_REQUIRES_AUTHORIZATION"
        elif score_change > 0:
            status = "RESEARCH_VALUE_RECALL_GATE_FAILED"
        else:
            status = "NO_GO_CANDIDATE_AP_GATE_FAILED"
    summary = out/"summary.json"
    write_json(summary,{**base,"status":status,"results":results,"cpu_seconds":perf_counter()-started,
                        "candidate_ap_definition":"binary candidate average precision; not RSNA-style AP"})
    publish_receipt(out,"quality_manifest.json",[*files,summary],{**identity,"candidate_manifest_sha256":sources})
    event(f"Train-only quality verification: {status}")


def package(run):
    out = run/"quality"
    if not verified_receipt(out,"quality_manifest.json"):
        raise ValueError("Quality result is missing or invalid")
    files = [out/"quality_manifest.json",out/"summary.json", run/"pilot_protocol.json",
             run/"pilot_plan/plan_receipt.json",run/"smoke/smoke_pass.json",run/"smoke/smoke_manifest.json",
             run/"smoke/trained.json",run/"detector/trained.json"]
    files.extend(out/name for name in read_json(out/"quality_manifest.json")["files"] if name != "summary.json")
    files.extend(run/name/"predictions_manifest.json" for name in ("quality_fit","quality_dev"))
    path = run/f"{run.name}-results.zip"
    if path.exists():
        with ZipFile(path) as z:
            if set(z.namelist()) != {p.relative_to(run).as_posix() for p in files} or any(
                z.read(p.relative_to(run).as_posix()) != p.read_bytes() for p in files
            ):
                raise ValueError("Prior result ZIP differs; preserve it")
    else:
        with atomic_output(path) as pending, ZipFile(pending,"w",ZIP_DEFLATED) as archive:
            for file in files:
                archive.write(file,file.relative_to(run).as_posix())
    event(f"Results ZIP: {path.name} | SHA-256 {sha256(path)}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode",choices=("preflight","smoke","train","candidates","quality","package"))
    parser.add_argument("--project",required=True,type=Path)
    parser.add_argument("--work",required=True,type=Path)
    args = parser.parse_args()
    compatibility = numpy_ap_compat()
    event(f"Pilot NumPy compatibility: {compatibility}")
    config = read_json(CONFIG)
    run = args.project/"E7/learned-quality"/config["run_id"]
    if args.mode == "package":
        package(run)
        return
    if not args.work.resolve().is_relative_to(Path("/content")) or args.work.resolve().is_relative_to(Path("/content/drive")):
        raise ValueError("Place the SSD work folder under Colab /content, outside Drive")
    roles, identity = prepare_run(args.project,run,config)
    if args.mode == "quality":
        quality_evaluation(run,roles,config,identity)
        return
    with stage("Verify runtime and official initialization"):
        runtime = cuda_runtime(config)
        initial = initialized(args.project,config)
        event(f"{runtime['gpu']} | official COCO SHA-256 {sha256(initial)}")
    data, provenance = stage_train_cache(args.project,args.work)
    run_work = args.work/"attempts"/run.name
    gpu_key = {**identity,"cache_zip_sha256":provenance["zip_sha256"]}
    if args.mode == "preflight":
        immutable(run/"preflight.json",{"identity":gpu_key,"initial_weights":config["initial_weights"],
                                       "roles":config["role_sizes"],"runtime":runtime})
    elif args.mode == "smoke":
        smoke(run,run_work,data,roles,initial,config,gpu_key,args.project)
    else:
        if not verified_receipt(run/"smoke","smoke_manifest.json",gpu_key,["smoke_pass.json","trained.json"]):
            raise ValueError("Run the separate successful GPU Smoke first")
        if not read_json(run/"smoke/smoke_pass.json")["budget_clear"]:
            raise RuntimeError("Smoke ETA exceeds the frozen 90 minute budget; report the receipt and stop")
        if args.mode == "train":
            train_detector(run,run_work,data,roles["detector_fit"],roles["detector_dev"],initial,config,gpu_key)
        else:
            generate(args.project,run,data,roles,config,gpu_key)


if __name__ == "__main__":
    main()
