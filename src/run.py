"""Drive snapshots for one local Ultralytics training run."""
import csv
import json
import platform
import shutil
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
from time import monotonic

from .dataset import SPLIT_FILES, atomic_output, sha256, verify_dataset, write_json
from .progress import event, stage

ARTIFACTS = ("weights/last.pt", "weights/best.pt", "results.csv")


def epochs_in(path):
    with Path(path).open(newline="", encoding="utf-8-sig") as stream:
        rows = csv.DictReader(stream, skipinitialspace=True)
        return [int(row["epoch"]) for row in rows]


def copy_atomic(source, target):
    checksum = sha256(source)
    with atomic_output(target) as pending:
        shutil.copyfile(source, pending)
        if sha256(pending) != checksum:
            raise OSError(f"Backup digest mismatch: {target}")


def valid_snapshot(run, fingerprint, total):
    for marker in sorted((Path(run) / "resume").glob("epoch-*/saved.json"), reverse=True):
        try:
            record = json.loads(marker.read_text(encoding="utf-8"))
            epoch = record["epoch"]
            if not (1 <= epoch <= total) or marker.parent.name != f"epoch-{epoch:03d}":
                continue
            if record["config_sha256"] != fingerprint:
                continue
            files = record["files"]
            required = (*ARTIFACTS, "args.yaml") if "args.yaml" in files else ARTIFACTS
            if all(sha256(marker.parent / name) == files[name] for name in required):
                if epochs_in(marker.parent / "results.csv") == list(range(1, epoch + 1)):
                    return epoch, marker.parent
        except (OSError, KeyError, ValueError, TypeError):
            continue
    return None


def verified_complete(run, total):
    run = Path(run)
    record = json.loads((run / "training_complete.json").read_text(encoding="utf-8"))
    if record["epochs"] != total or epochs_in(run / "results.csv") != list(range(1, total + 1)):
        raise ValueError("Incomplete epoch history")
    files = record["files"]
    required = (*ARTIFACTS, "run_config.json", *(("args.yaml",) if "args.yaml" in files else ()))
    for name in required:
        if sha256(run / name) != record["files"][name]:
            raise ValueError(f"Completed run digest mismatch: {name}")
    return run / "weights/best.pt"


def dataset_provenance(local_yaml):
    if local_yaml.resolve() != local_yaml.parent.resolve() / "data.yaml":
        raise ValueError("Use the verified dataset data.yaml")
    return {
        name: sha256(local_yaml.parent / name)
        for name in ("cache_manifest.json", "prepared_manifest.json", "data.yaml")
        if (local_yaml.parent / name).is_file()
    }


def verify_run_data(run, local_yaml, groups):
    local_yaml = Path(local_yaml)
    verify_dataset(local_yaml.parent, groups)
    config = json.loads((Path(run) / "run_config.json").read_text(encoding="utf-8"))
    if config["dataset_provenance"] != dataset_provenance(local_yaml):
        raise ValueError("Evaluation dataset differs from training dataset")


def train_ssd(local_yaml, groups, manifest, drive_run, local_project, params, revision, model="yolov8n.pt",
              *, confirm_batch=False):
    local_yaml, drive_run, local_project = map(Path, (local_yaml, drive_run, local_project))
    drive_mount = Path("/content/drive")
    if any(path.resolve().is_relative_to(drive_mount) for path in (local_yaml, local_project)):
        raise ValueError("Place the YOLO dataset and training project on Colab SSD")
    verify_dataset(local_yaml.parent, groups)
    cache_marker = local_yaml.parent / "cache_manifest.json"
    prepared_marker = local_yaml.parent / "prepared_manifest.json"
    if cache_marker.is_file():
        marker = json.loads(cache_marker.read_text(encoding="utf-8"))
        actual = {name: marker.get(f"{Path(name).stem}_sha256") for name in SPLIT_FILES}
    elif prepared_marker.is_file():
        marker = json.loads(prepared_marker.read_text(encoding="utf-8"))
        actual = marker.get("splits")
        if marker.get("inputs") != manifest["inputs"]:
            raise ValueError("Prepared dataset source does not match the training manifest")
    else:
        raise ValueError("SSD dataset has no verified provenance marker")
    if actual != manifest["splits"]:
        raise ValueError("SSD split does not match the training manifest")
    if marker.get("image_size") != params.get("imgsz"):
        raise ValueError("SSD dataset resolution does not match training settings")
    provenance = dataset_provenance(local_yaml)
    if not revision:
        raise ValueError("Record the source revision or source digest")
    import numpy as np
    import torch
    import ultralytics
    from ultralytics import YOLO

    if not torch.cuda.is_available():
        raise RuntimeError("Select a Colab GPU runtime")
    total = params["epochs"]
    local_run = local_project / drive_run.name
    config = {"run_id": drive_run.name, "revision": revision, "model": model, "training": params,
              "splits": manifest["splits"], "inputs": manifest["inputs"], "local_yaml": str(local_yaml),
              "dataset_provenance": provenance,
              "local_project": str(local_project), "environment": {
                  "python": platform.python_version(), "torch": str(torch.__version__),
                  "ultralytics": ultralytics.__version__, "numpy": np.__version__,
                  "gpu": torch.cuda.get_device_name(params.get("device", 0)),
              }}
    config_path = drive_run / "run_config.json"
    for package in ("pandas", "pydicom", "Pillow", "albumentations", "torchvision"):
        try:
            config["environment"][package] = version(package)
        except PackageNotFoundError:
            config["environment"][package] = None
    if config_path.is_file():
        if json.loads(config_path.read_text(encoding="utf-8")) != config:
            raise ValueError("Run settings changed; use the original settings or a new run ID")
    else:
        drive_run.mkdir(parents=True, exist_ok=False)
        write_json(config_path, config)
    if (drive_run / "training_complete.json").is_file():
        return verified_complete(drive_run, total)

    fingerprint = sha256(config_path)
    prior = valid_snapshot(drive_run, fingerprint, total)
    if prior is None and any((drive_run / "resume").glob("epoch-*")):
        raise ValueError("No verified checkpoint; preserve the existing run and inspect its backups")
    if prior and prior[0] == total:
        final_source = prior[1]
    else:
        if local_run.exists():
            raise FileExistsError(f"Preserve the existing local run before restoring: {local_run}")
        if prior:
            for name in ARTIFACTS:
                copy_atomic(prior[1] / name, local_run / name)

        previous = json.loads((prior[1] / "saved.json").read_text()) if prior else {}
        best_epoch = previous.get("best_epoch")
        started = monotonic()
        prior_seconds = previous.get("elapsed_seconds", 0)
        recorded_peak = previous.get("gpu_peak_allocated_bytes") or 0
        peak_memory = getattr(torch.cuda, "max_memory_allocated", None)

        def backup(trainer):
            nonlocal best_epoch
            epoch = trainer.epoch + 1
            if getattr(trainer, "fitness", None) == getattr(trainer, "best_fitness", None):
                best_epoch = epoch
            snapshot = drive_run / "resume" / f"epoch-{epoch:03d}"
            with stage("Checkpoint Backup", f"epoch {epoch}/{total} | {snapshot}"):
                sources = (Path(trainer.last), Path(trainer.best), Path(trainer.csv))
                for source, name in zip(sources, ARTIFACTS, strict=True):
                    copy_atomic(source, snapshot / name)
                saved_names = list(ARTIFACTS)
                args = Path(trainer.csv).parent / "args.yaml"
                if args.is_file():
                    copy_atomic(args, snapshot / args.name)
                    saved_names.append(args.name)
                peak = max(recorded_peak, peak_memory(params.get("device", 0))) if peak_memory else None
                evidence = {}
                if confirm_batch:
                    loader = trainer.train_loader
                    if len(loader) != 1 or loader.batch_size != params["batch"] or len(loader.dataset) != params["batch"]:
                        raise ValueError("Smoke did not exercise one full training batch")
                    evidence = {"full_batch": loader.batch_size, "image_size": trainer.args.imgsz,
                                "dataset_zip_sha256": marker["zip_sha256"]}
                write_json(snapshot / "saved.json", {"epoch": epoch, "config_sha256": fingerprint,
                           "best_epoch": best_epoch, "resumed": prior is not None,
                           "elapsed_seconds": prior_seconds + monotonic() - started,
                           "gpu_peak_allocated_bytes": peak,
                           "files": {name: sha256(snapshot / name) for name in saved_names}, **evidence})
            try:
                with Path(trainer.csv).open(newline="", encoding="utf-8-sig") as stream:
                    latest = {}
                    for latest in csv.DictReader(stream, skipinitialspace=True):
                        pass
            except (OSError, UnicodeError, csv.Error):
                latest = {}
            keys = ("train/box_loss", "train/cls_loss", "train/dfl_loss", "metrics/precision(B)",
                    "metrics/recall(B)", "metrics/mAP50(B)", "metrics/mAP50-95(B)")
            summary = " | ".join(f"{key}={latest[key]}" for key in keys if key in latest)
            memory = f" | GPU peak allocated={peak/2**30:.2f} GiB" if peak is not None else ""
            event(f"[Training] epoch {epoch}/{total} summary | {summary or 'results.csv saved'}{memory}")

        detector = YOLO(str(local_run / "weights/last.pt") if prior else model)
        detector.add_callback("on_model_save", backup)
        detail = f"{drive_run.name} | {'resume from epoch ' + str(prior[0]) if prior else 'new run'}"
        with stage("Training", detail):
            if prior:
                detector.train(resume=True)
            else:
                detector.train(data=str(local_yaml), project=str(local_project), name=drive_run.name, **params)
        final_source = local_run
    if epochs_in(final_source / "results.csv") != list(range(1, total + 1)):
        raise ValueError("Training did not reach the planned epoch count")
    with stage("Checkpoint Backup", f"final weights and training files | {drive_run}"):
        for name in ARTIFACTS:
            copy_atomic(final_source / name, drive_run / name)
        if (final_source / "args.yaml").is_file():
            copy_atomic(final_source / "args.yaml", drive_run / "args.yaml")
    last_snapshot = valid_snapshot(drive_run, fingerprint, total)
    record = json.loads((last_snapshot[1] / "saved.json").read_text()) if last_snapshot else {}
    final_names = [*ARTIFACTS, "run_config.json"]
    if (drive_run / "args.yaml").is_file():
        final_names.append("args.yaml")
    write_json(drive_run / "training_complete.json", {"epochs": total, "split_hashes": manifest["splits"],
               "best_epoch": record.get("best_epoch"),
               "checkpointed_elapsed_seconds": record.get("elapsed_seconds"),
               "gpu_peak_allocated_bytes": record.get("gpu_peak_allocated_bytes"),
               "single_process": not any(json.loads(path.read_text()).get("resumed")
                                         for path in (drive_run / "resume").glob("epoch-*/saved.json")),
               "files": {name: sha256(drive_run / name) for name in final_names}})
    return verified_complete(drive_run, total)


def validate(run, total, local_yaml, groups, image_size=512, *, output_name="E0_metrics.csv",
             validation_options=None, measure_capacity=False):
    import pandas as pd

    options = dict(validation_options or {})
    weight = verified_complete(run, total)
    verify_run_data(run, local_yaml, groups)
    report = Path(run) / "evaluation"
    provenance = {"best_sha256": sha256(weight), "dataset_yaml_sha256": sha256(local_yaml),
                  "image_size": image_size, "batch": 16, "split": "val"}
    if options:
        provenance["options"] = options
    output, marker = report / output_name, report / "validation_manifest.json"
    if output.exists() and marker.is_file():
        record = json.loads(marker.read_text())
        if record.get("settings") == provenance and record.get("sha256") == sha256(output):
            return pd.read_csv(output)
        if not options and record == provenance:
            return pd.read_csv(output)
        raise ValueError("Existing validation has different provenance or checksum")
    from ultralytics import YOLO

    detector = YOLO(str(weight))
    measurement = {}
    if measure_capacity:
        from ultralytics.utils.torch_utils import get_flops

        measurement = {"parameters": sum(p.numel() for p in detector.model.parameters()),
                       "gflops": get_flops(detector.model, image_size) or None,
                       "checkpoint_bytes": weight.stat().st_size}
        event(f"[Model Capacity] {measurement}")
    metrics = detector.val(data=str(local_yaml), split="val", imgsz=image_size,
                           batch=16, plots=True, project=str(report), name="yolo_val",
                           exist_ok=False, **options)
    if measure_capacity:
        measurement["inference_ms_per_image"] = metrics.speed["inference"]
    result = pd.DataFrame([{"precision": metrics.box.mp, "recall": metrics.box.mr,
                            "mAP50": metrics.box.map50, "mAP50_95": metrics.box.map}])
    with atomic_output(output) as pending:
        result.to_csv(pending, index=False)
    write_json(marker, {"settings": provenance, "sha256": sha256(output),
                        **({"capacity": measurement} if measure_capacity else {})})
    return result

def diagnose(run, total, local_yaml, split_dir, source_labels, image_size=512,
             confidence=0.10, nms_iou=0.70, match_iou=0.50):
    """Save the Notebook's score-ordered one-to-one box diagnosis by image class."""
    import pandas as pd
    from tqdm.auto import tqdm
    from ultralytics import YOLO

    from .dataset import LABEL_FILES, SPLIT_FILES, read_split

    groups, manifest = read_split(split_dir, source_labels)
    root = Path(local_yaml).parent
    weight = verified_complete(run, total)
    verify_run_data(run, local_yaml, groups)
    labels = pd.read_csv(Path(source_labels) / LABEL_FILES[0])
    truth = {
        pid: group[["x", "y", "width", "height"]].itertuples(index=False, name=None)
        for pid, group in labels.loc[labels.Target.eq(1)].groupby("patientId")
    }
    detail_path = Path(run) / "evaluation" / "E0_per_image_errors.csv"
    summary_path = detail_path.with_name("E0_class_errors.csv")
    marker = detail_path.with_name("diagnosis_manifest.json")
    provenance = {"checkpoint": sha256(weight), "splits": manifest["splits"],
                  "size": image_size, "confidence": confidence, "nms_iou": nms_iou, "match_iou": match_iou}
    if marker.exists():
        if json.loads(marker.read_text()) != provenance:
            raise ValueError("Diagnosis settings changed")
    else:
        if detail_path.exists() or summary_path.exists():
            raise FileExistsError("Existing diagnosis has no verified provenance")
        write_json(marker, provenance)
    fields = ["patientId", "class", "tp", "fp", "fn", "n_pred", "n_gt"]
    detail = pd.read_csv(detail_path) if detail_path.exists() else pd.DataFrame(columns=fields)
    if not detail.patientId.is_unique or not set(detail.patientId) <= groups["val"]:
        raise ValueError("Invalid diagnosis progress")
    val = pd.read_csv(Path(split_dir) / SPLIT_FILES[1])
    remaining = val.loc[~val.patientId.isin(detail.patientId), ["patientId", "class"]]
    if not remaining.empty:
        detector = YOLO(str(weight))
        for offset in tqdm(range(0, len(remaining), 16), desc="Validation diagnosis", unit="batch"):
            items = list(remaining.iloc[offset:offset + 16].itertuples(index=False, name=None))
            paths = [str(root / "images/val" / f"{pid}.png") for pid, _ in items]
            predictions = detector.predict(paths, imgsz=image_size, conf=confidence, iou=nms_iou, verbose=False)
            rows = []
            for (pid, image_class), result in zip(items, predictions, strict=True):
                if Path(result.path).stem != pid:
                    raise ValueError("Prediction ID does not match input")
                scale = 1024 / image_size
                boxes = [(score, (x1*scale, y1*scale, (x2-x1)*scale, (y2-y1)*scale))
                         for (x1, y1, x2, y2), score in
                         zip(result.boxes.xyxy.cpu().tolist(), result.boxes.conf.cpu().tolist(), strict=True)]
                targets = list(truth.get(pid, ()))
                tp, fp, fn = match_boxes(boxes, targets, match_iou)
                rows.append((pid, image_class, tp, fp, fn, len(boxes), len(targets)))
            detail = pd.concat([detail, pd.DataFrame(rows, columns=fields)], ignore_index=True)
            with atomic_output(detail_path) as pending:
                detail.to_csv(pending, index=False)
    summary = detail.groupby("class").agg(images=("patientId", "size"), tp=("tp", "sum"),
                                          fp=("fp", "sum"), fn=("fn", "sum"),
                                          images_with_fp=("fp", lambda values: values.gt(0).sum()))
    summary["fp_per_image"] = summary.fp / summary.images
    with atomic_output(summary_path) as pending:
        summary.to_csv(pending)
    return summary


def box_assignments(predictions, targets, threshold):
    def iou(a, b):
        ax, ay, aw, ah = a
        bx, by, bw, bh = b
        width = max(0, min(ax+aw, bx+bw) - max(ax, bx))
        height = max(0, min(ay+ah, by+bh) - max(ay, by))
        intersection = width * height
        union = aw*ah + bw*bh - intersection
        return intersection / union if union > 0 else 0

    matched = set()
    assignments = []
    order = sorted(range(len(predictions)), key=lambda index: predictions[index][0], reverse=True)
    for prediction_index in order:
        _, prediction = predictions[prediction_index]
        candidates = ((iou(prediction, target), index) for index, target in enumerate(targets)
                      if index not in matched)
        score, index = max(candidates, default=(-1, -1))
        if score >= threshold:
            matched.add(index)
        assignments.append((prediction_index, index if score >= threshold else None, max(0, score)))
    return assignments


def match_boxes(predictions, targets, threshold):
    assignments = box_assignments(predictions, targets, threshold)
    tp = sum(index is not None for _, index, _ in assignments)
    return tp, len(predictions) - tp, len(targets) - tp
