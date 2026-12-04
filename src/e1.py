"""Explicit Colab entry point for the planned E1 duration experiment."""
import argparse
import hashlib
import json
import platform
import shutil
import warnings
from pathlib import Path

from .analysis import (METRICS, baseline_data, build_tables, draw_reports, report_files,
                       prediction_evidence, publish_receipt, read_csv, read_json, save_rows, verified_receipt)
from .dataset import (LABEL_FILES, build_cache, inspect_cache, read_split, require_ssd, sha256,
                      stage_cache, verify_dataset, write_json)
from .run import ARTIFACTS, train_ssd, validate, verified_complete, verify_run_data
from .progress import event, run_log, stage

REPO = Path(__file__).resolve().parents[1]
RUN_ID = "e1_yolov8n_30ep_v1"
EPOCHS = 30
SMOKE_ID = "e1_smoke_yolov8n_1ep_v2"
SMOKE_COUNTS = (12, 6)
TRAIN_FILES = (*ARTIFACTS, "args.yaml", "run_config.json", "training_complete.json")
EVAL_FILES = ("evaluation_settings.json", "metrics.json", "yolo_metrics.csv",
              "validation_manifest.json", "predictions.jsonl", "predictions_manifest.json")


def layout(project):
    return project / "E1/runs" / RUN_ID, project / "E0_rerun/splits/stage2_seed42_v1"


def verified_split(folder, baseline, raw=None):
    groups, manifest = read_split(folder, raw)
    if (manifest["splits"] != baseline["split_hashes"]
            or manifest["inputs"] != baseline["source_csv_hashes"]
            or sha256(folder / "manifest.json") != baseline["split_manifest_sha256"]):
        raise ValueError("Fixed split does not match the verified E0 SSD baseline")
    return groups, manifest


def cache_paths(project):
    archive = project / "dataset_cache/stage2_yolo512_seed42_v1.zip"
    return archive, archive.with_suffix(".json")


def prepare_ssd(project, work, split, prepared):
    archive, sidecar = cache_paths(project)
    if not archive.exists() and not sidecar.exists():
        if prepared is None:
            base = project / "E0_rerun/prepared"
            candidates = list(base.glob("stage2_v1_*_bilinear512_pillow11.3.0/data.yaml"))
            if len(candidates) != 1:
                raise FileNotFoundError("Supply --prepared with the verified E0 prepared dataset path")
            prepared = candidates[0].parent
        with stage("ZIP Build", str(archive)):
            build_cache(prepared, split, archive, sidecar, work)
    return stage_cache(archive, sidecar, split, work / "dataset")


def ensure_ap_numpy(np):
    """Use the same process-local compatibility alias as the verified E0 notebook."""
    if callable(getattr(np, "trapz", None)):
        return "numpy.trapz (native)" if np.trapz is not getattr(np, "trapezoid", None) else "numpy.trapezoid alias"
    replacement = getattr(np, "trapezoid", None)
    if not callable(replacement):
        raise RuntimeError("Ultralytics AP requires numpy.trapz or numpy.trapezoid; install requirements.txt")
    np.trapz = replacement
    return "numpy.trapezoid alias"


def verify_augmentations(wrapper, caught):
    transform = wrapper.transform
    if transform is None:
        raise RuntimeError("Ultralytics disabled Albumentations; the E0 active transforms are required")
    if wrapper.p != 1 or transform.p != 1 or wrapper.contains_spatial:
        raise RuntimeError("Unexpected Albumentations wrapper settings")
    transforms = transform.transforms
    active = {type(op).__name__: op for op in transforms if op.p}
    probabilities = {name: op.p for name, op in active.items()}
    if (tuple(active) != ("Blur", "MedianBlur", "ToGray", "CLAHE")
            or len(active) != sum(bool(op.p) for op in transforms) or probabilities != {
        "Blur": .01, "MedianBlur": .01, "ToGray": .01, "CLAHE": .01,
    }):
        raise RuntimeError(f"Unexpected active Albumentations transforms: {probabilities}")
    actual = (tuple(active["Blur"].blur_limit), tuple(active["MedianBlur"].blur_limit),
              active["ToGray"].num_output_channels, active["ToGray"].method,
              tuple(active["CLAHE"].clip_limit), tuple(active["CLAHE"].tile_grid_size))
    if actual != ((3, 7), (3, 7), 3, "weighted_average", (1.0, 4.0), (8, 8)):
        raise RuntimeError(f"Active Albumentations parameters differ from E0: {actual}")
    compression = [op for op in transforms if type(op).__name__ == "ImageCompression"]
    if len(compression) != 1 or compression[0].p != 0:
        raise RuntimeError("ImageCompression must be present and inactive (p=0)")
    for warning in caught:
        message = str(warning.message)
        if ("quality_lower" in message and "ImageCompression" in message
                and Path(warning.filename).name == "augment.py"):
            event("[Environment] Expected ImageCompression quality_lower warning; verified p=0")
        else:
            event(f"[Environment] Albumentations warning: {message}")
    return probabilities


def verify_evaluation_runtime():
    import numpy as np
    import torch
    import ultralytics
    import albumentations
    import torchvision
    from torchvision.ops import nms
    from ultralytics.data.augment import Albumentations
    from ultralytics.utils.metrics import compute_ap

    event(f"[Environment] Python {platform.python_version()} | NumPy {np.__version__} | "
          f"PyTorch {torch.__version__} CUDA={torch.version.cuda} | torchvision {torchvision.__version__} | "
          f"Ultralytics {ultralytics.__version__} | Albumentations {albumentations.__version__}")
    if ultralytics.__version__ != "8.3.40" or np.__version__ != "2.4.6" or albumentations.__version__ != "2.0.8":
        raise RuntimeError("Install this branch's pinned requirements.txt and restart the Colab runtime")
    mode = ensure_ap_numpy(np)
    ap, _, _ = compute_ap(np.array([1.0]), np.array([1.0]))
    if not np.isclose(ap, 0.995):
        raise RuntimeError(f"Ultralytics AP compatibility probe returned {ap!r}")
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        wrapper = Albumentations()
    active = verify_augmentations(wrapper, caught)
    event(f"[Environment] AP probe passed using {mode} | active augmentations={active}")
    # Probe the same NumPy bridge and CUDA NMS kernel used later by evaluation.
    boxes = torch.from_numpy(np.array([[0, 0, 1, 1]], dtype=np.float32)).to("cuda:0")
    if nms(boxes, torch.ones(1, device=boxes.device), 0.7).tolist() != [0]:
        raise RuntimeError("PyTorch/torchvision CUDA NMS validation probe failed")


def preflight(work, require_gpu):
    event(f"[Environment] SSD free: {shutil.disk_usage(work).free / 2**30:.2f} GiB")
    if shutil.disk_usage(work).free < 2**30:
        raise OSError("Need at least 1 GiB of additional SSD space for outputs")
    if require_gpu:
        import torch

        if not torch.cuda.is_available():
            raise RuntimeError("Enable GPU in Colab")
        with stage("Runtime Compatibility", "NumPy AP, Albumentations, PyTorch/torchvision CUDA NMS"):
            verify_evaluation_runtime()
        free, total = torch.cuda.mem_get_info(0)
        event(f"[Environment] {torch.cuda.get_device_name(0)} | GPU free {free/2**30:.2f} / {total/2**30:.2f} GiB")
        if free < 8 * 2**30:
            raise RuntimeError("GPU free memory is below the preflight floor; keep batch=32 and select a suitable GPU")


def implementation_digest(repo, extra=()):
    keys = ("src/dataset.py", "src/run.py", "src/analysis.py", "src/e1.py", "configs/E1.json", "requirements.txt")
    return hashlib.sha256("".join(sha256(repo / key) for key in (*keys, *extra)).encode()).hexdigest()


def predictor(weight, yaml, split_file, source_csv, settings):
    truth = {}
    for row in read_csv(source_csv):
        if row["Target"] == "1":
            truth.setdefault(row["patientId"], []).append([float(row[k]) for k in ("x", "y", "width", "height")])
    groups = {row["patientId"]: row["class"] for row in read_csv(split_file)}
    detector = None

    def predict(ids):
        nonlocal detector
        if detector is None:
            from ultralytics import YOLO

            detector = YOLO(str(weight))
        paths = [str(yaml.parent / "images/val" / f"{pid}.png") for pid in ids]
        outputs = detector.predict(paths, imgsz=512, conf=settings["floor"], iou=settings["nms_iou"],
                                   max_det=settings["max_det"], device=0, verbose=False)
        rows = []
        for pid, result in zip(ids, outputs, strict=True):
            if Path(result.path).stem != pid:
                raise ValueError("Model returned a different validation image")
            boxes = []
            for (x1, y1, x2, y2), score, label in zip(result.boxes.xyxy.cpu().tolist(),
                    result.boxes.conf.cpu().tolist(), result.boxes.cls.cpu().tolist(), strict=True):
                boxes.append([score, int(label), x1 * 2, y1 * 2, (x2 - x1) * 2, (y2 - y1) * 2])
            rows.append({"patientId": pid, "group": groups[pid], "gt": truth.get(pid, []), "predictions": boxes})
        return rows

    return predict


def run_analysis(run, split, groups, settings, baseline, yaml=None, raw=None, *, epochs=EPOCHS, extra=()):
    figures, tables = report_files(settings)
    plots = tuple(f"plots/{name}.png" for name in figures)
    weight = verified_complete(run, epochs)
    for name in TRAIN_FILES:
        if not (run / name).is_file():
            raise FileNotFoundError(f"Missing training artifact: {name}")
    root = run / "evaluation"
    root.mkdir(parents=True, exist_ok=True)
    settings_file = root / "evaluation_settings.json"
    if settings_file.exists() and read_json(settings_file) != settings:
        raise ValueError("Evaluation settings changed; preserve the verified evaluation")
    if not settings_file.exists():
        write_json(settings_file, settings)

    training_hash = sha256(run / "training_complete.json")
    final_settings = {"training": training_hash, "evaluation": settings,
                      "baseline": baseline["source"], "analysis_revision": implementation_digest(REPO, extra)}
    final_files = [*TRAIN_FILES, "evaluation_manifest.json", "plot_manifest.json",
                   *(f"evaluation/{name}" for name in (*EVAL_FILES, *tables, *plots))]
    if settings.get("experiment") == "E2" and settings.get("smoke"):
        final_files.append("resume/epoch-001/saved.json")
    with stage("Final Verification", "check for a reusable complete result"):
        already_complete = verified_receipt(run, "result_manifest.json", final_settings, final_files)
    if already_complete:
        event("[Final Verification] BACKUP_COMPLETE | verified existing results")
        return

    event("[Training] TRAIN_COMPLETE | reusing verified weights and training history")
    native_csv, native_receipt = root / "yolo_metrics.csv", root / "validation_manifest.json"
    if yaml is not None:
        with stage("Dataset Check", "evaluation dataset vs training provenance"):
            verify_run_data(run, yaml, groups)
    native_is_valid = (native_csv.is_file() and native_receipt.is_file()
                       and read_json(native_receipt).get("sha256") == sha256(native_csv))
    if not native_is_valid:
        if yaml is None:
            raise ValueError("Native Validation is missing or damaged; restore from Drive or rerun Validation")
        if native_csv.is_file() and native_receipt.is_file():
            raise ValueError("Damaged native Validation artifact; restore the verified copy before retrying")
        with stage("Validation", f"native YOLO | {len(groups['val']):,} images"):
            validate(run, epochs, yaml, groups, output_name=native_csv.name,
                     validation_options=settings["native"], **({"measure_capacity": True} if extra else {}))
    else:
        event("[Validation] SKIP | verified metrics file reused")
    native = read_json(native_receipt)
    recorded = native["settings"]
    if (recorded["best_sha256"] != sha256(weight) or recorded["options"] != settings["native"]
            or recorded["image_size"] != 512 or recorded["batch"] != 16 or recorded["split"] != "val"):
        raise ValueError("Native validation settings do not match")
    row, = read_csv(native_csv)
    metrics = {key: float(row[key]) for key in METRICS}
    if not all(0 <= value <= 1 for value in metrics.values()):
        raise ValueError("Invalid native validation metrics")
    event("[Validation] " + " | ".join(f"{key}={value:.6f}" for key, value in metrics.items()))
    metrics_file = root / "metrics.json"
    if not metrics_file.exists() or read_json(metrics_file) != metrics:
        write_json(metrics_file, metrics)

    val_rows = read_csv(split / "val_split.csv")
    ids = [entry["patientId"] for entry in val_rows]
    prediction_settings = {**settings, "best_sha256": sha256(weight)}
    predict = None
    if not verified_receipt(root, "predictions_manifest.json", prediction_settings, ["predictions.jsonl"]):
        if yaml is not None:
            predict = predictor(weight, yaml, split / "val_split.csv", raw / LABEL_FILES[0], settings)
    with stage("Diagnostic Predictions", f"{len(ids):,} images"):
        rows = prediction_evidence(root, ids, prediction_settings, predict)
    if predict is None:
        event("[Diagnostic Predictions] verified saved evidence; no new GPU inference")
    if any(row["group"] != entry["class"] for row, entry in zip(rows, val_rows, strict=True)):
        raise ValueError("Prediction groups differ from the validation split")
    table_settings = {**final_settings, "predictions": sha256(root / "predictions.jsonl"),
                      "native_metrics": sha256(native_csv)}
    eval_names = [f"evaluation/{name}" for name in (*EVAL_FILES, *tables)]
    if not verified_receipt(run, "evaluation_manifest.json", table_settings, eval_names):
        with stage("Error Analysis", "pairing, threshold sweep and baseline comparison"):
            record = read_json(run / "training_complete.json")
            build_tables(root, run, baseline, {**settings, "single_process": record.get("single_process"),
                         "best_epoch": record.get("best_epoch"),
                         "checkpointed_elapsed_seconds": record.get("checkpointed_elapsed_seconds"),
                         "gpu_peak_allocated_bytes": record.get("gpu_peak_allocated_bytes")}, rows, metrics, epochs)
            publish_receipt(run, "evaluation_manifest.json", [run / name for name in eval_names], table_settings)
    else:
        event("[Error Analysis] SKIP | verified analysis tables reused")
    event("[Error Analysis] EVAL_COMPLETE")
    plot_names = [f"evaluation/{name}" for name in plots]
    plot_settings = {"input": sha256(root / "plot_data.json"), "analysis_revision": final_settings["analysis_revision"]}
    if not verified_receipt(run, "plot_manifest.json", plot_settings, plot_names):
        with stage("Plot Generation", f"{len(figures)} required figures"):
            outputs = draw_reports(root, read_json(root / "plot_data.json"))
            publish_receipt(run, "plot_manifest.json", outputs, plot_settings)
    else:
        event(f"[Plot Generation] SKIP | all {len(figures)} figures verified")
    event("[Plot Generation] PLOTS_COMPLETE")
    with stage("Final Verification", f"Drive manifest | {run}"):
        publish_receipt(run, "result_manifest.json", [run / name for name in final_files], final_settings)
        if not verified_receipt(run, "result_manifest.json", final_settings, final_files):
            raise ValueError("Drive result manifest verification failed")
    event(f"[Final Verification] BACKUP_COMPLETE | {run / 'result_manifest.json'}")


def smoke_split(source, manifest, destination, quotas=((4, 4, 4), (2, 2, 2))):
    """Select deterministic examples within each already-verified partition."""
    from .analysis import GROUPS

    destination.mkdir(parents=True, exist_ok=True)
    files = ("train_split.csv", "val_split.csv")
    selected = {}
    counts = tuple(map(sum, quotas))
    for name, limits in zip(files, quotas, strict=True):
        rows = read_csv(source / name)
        sample = []
        for group, per_group in zip(GROUPS, limits, strict=True):
            group_rows = sorted((row for row in rows if row["class"] == group),
                                key=lambda row: row["patientId"])
            if len(group_rows) < per_group:
                raise ValueError(f"Not enough examples in {group} for smoke test")
            sample.extend(group_rows[:per_group])
        selected[name] = sample
    marker = destination / "manifest.json"
    if marker.is_file():
        groups, prior = read_split(destination, counts=counts)
        if (prior.get("source_splits") != manifest["splits"] or prior["inputs"] != manifest["inputs"]
                or any(read_csv(destination / name) != selected[name] for name in files)):
            raise ValueError("Existing smoke split differs from the selected E0 subset")
        return groups, prior
    for name in files:
        save_rows(destination / name, ("patientId", "class", "Target"), selected[name])
    write_json(marker, {"inputs": manifest["inputs"], "source_splits": manifest["splits"],
                        "splits": {name: sha256(destination / name) for name in files},
                        "purpose": "smoke; excluded from formal research"})
    return read_split(destination, counts=counts)


def main(argv=None, *, profile=None):
    name = profile["name"] if profile else "E1"
    run_id = profile["run_id"] if profile else RUN_ID
    smoke_id = profile["smoke_id"] if profile else SMOKE_ID
    parser = argparse.ArgumentParser(description=f"Colab entry point for {name}")
    parser.add_argument("mode", choices=("preflight", "smoke", "smoke-e2e", "verify-smoke",
                                         "train", "offline", "verify"))
    parser.add_argument("--project", type=Path, required=True, help="Private Drive RSNA_Project directory")
    parser.add_argument("--work", type=Path, default=Path(f"/content/rsna_{name.lower()}"))
    parser.add_argument("--raw", type=Path, help="Stage 2 CSV directory, defaults to PROJECT/stage_2")
    if not profile:
        parser.add_argument("--prepared", type=Path, help="Existing E0 prepared dataset if cache is missing")
        parser.add_argument("--e0-zip", type=Path, help="Private verified SSD export for baseline curves and timing")
    args = parser.parse_args(argv)
    project = args.project.resolve()
    if project.is_relative_to(REPO):
        raise ValueError("Keep private data and output outside the Git repository")
    run, split = layout(project)
    run = project / name / "runs" / run_id
    smoke = args.mode in ("smoke-e2e", "verify-smoke")
    epochs = 1 if smoke else EPOCHS
    if smoke:
        run = project / name / "smoke/runs" / smoke_id
    if smoke:
        log_dir = project / name / "smoke/run_logs" / smoke_id
    else:
        log_dir = project / name / "run_logs" / run_id
    args.profile = profile
    with run_log(log_dir), stage("Run", f"{args.mode} | {run.name}"):
        execute(args, project, run, split, smoke, epochs)


def execute_verify(run, epochs, settings):
    figures, tables = report_files(settings)
    required = [*TRAIN_FILES, "evaluation_manifest.json", "plot_manifest.json",
                *(f"evaluation/{name}" for name in (*EVAL_FILES, *tables)),
                *(f"evaluation/plots/{name}.png" for name in figures)]
    if settings.get("experiment") == "E2" and settings.get("smoke"):
        required.append("resume/epoch-001/saved.json")
    with stage("Final Verification", str(run)):
        verified_complete(run, epochs)
        if not verified_receipt(run, "result_manifest.json", required=required):
            raise ValueError("Missing or invalid result manifest")
    event(f"[Final Verification] BACKUP_COMPLETE | {run}")


def execute(args, project, run, split, smoke, epochs):
    profile = getattr(args, "profile", None)
    extra = profile["sources"] if profile else ()
    experiment_settings = {"experiment": "E2"} if profile else {}
    if args.mode in ("verify", "verify-smoke"):
        if profile and smoke:
            profile["verify_smoke"](run)
        else:
            execute_verify(run, epochs, experiment_settings)
        return
    e0 = read_json(REPO / "configs/E0.json")["rerun"]
    e1 = read_json(REPO / "configs/E1.json")
    if e1["split_version"] != e0["split_version"]:
        raise ValueError("E1 must use the E0 SSD fixed split")
    params = {**e0["training"], **e1["training_overrides"], "pretrained": True}
    baseline = profile["baseline"](params, e0, project) if profile else None
    raw = args.raw or project / "stage_2"
    with stage("Dataset Check", "fixed split SHA-256 and train/validation separation"):
        groups, manifest = verified_split(split, e0)
    work = args.work.resolve()
    if args.mode in ("preflight", "smoke", "smoke-e2e", "train"):
        if not work.is_relative_to(Path("/content")) or work.is_relative_to(Path("/content/drive")):
            raise ValueError("Use the Colab local SSD under /content")
        work.mkdir(parents=True, exist_ok=True)
    if args.mode in ("preflight", "smoke"):
        with stage("Preflight", "raw CSV files, cache sidecar, ZIP index and GPU"):
            verified_split(split, e0, raw)
            preflight(work, require_gpu=True)
            cache, sidecar = cache_paths(project)
            _, provenance, members = inspect_cache(cache, sidecar, split)
            if profile:
                profile["check_cache"](project, baseline, provenance)
            if not (work / "dataset").exists():
                require_ssd(work, cache.stat().st_size + sum(members.values()) + 4096*len(members) + 2**30)
        event("[ZIP Copy] SKIP | preflight only; byte-level hash is checked at staging")
        return
    original_split = split
    if smoke:
        work = work / "smoke"
        work.mkdir(parents=True, exist_ok=True)
        split = (project / "E2/smoke/splits" / profile["smoke_id"] if profile
                 else project / "E1/smoke/splits" / SMOKE_ID)
        groups, manifest = smoke_split(original_split, manifest, split,
                                       profile["quotas"] if profile else ((4, 4, 4), (2, 2, 2)))
    if not profile:
        baseline = baseline_data(REPO, None if smoke else args.e0_zip)
    settings = {**e0["diagnosis"], "floor": 0.001, "max_det": 300,
                "native": {"conf": 0.001, "iou": 0.70, "max_det": 300, "device": 0},
                "splits": manifest["splits"], "coordinate_space": "1024px XYWH",
                "prediction_kind": "post-NMS; fixed IoU and maximum detections",
                "matching": "score-descending greedy, one-to-one, same as E0",
                "validation_images": len(groups["val"]), **experiment_settings}
    if profile and not smoke and settings != {**baseline["evaluation"], **experiment_settings}:
        raise ValueError("E2 evaluation differs from the verified E1 evaluation")
    if smoke:
        settings["smoke"] = True
    if args.mode in ("smoke-e2e", "train"):
        complete = (run / "training_complete.json").exists()
        if complete:
            verified_complete(run, epochs)
        if complete:
            try:
                run_analysis(run, split, groups, settings, baseline, epochs=epochs, extra=extra)
                return
            except ValueError as error:
                if "inference is required" not in str(error) and "Native Validation is missing" not in str(error):
                    raise
        with stage("Preflight", "source CSV hashes, SSD and GPU"):
            verified_split(original_split, e0, raw)
            preflight(work, require_gpu=True)
            if profile:
                cache, sidecar = cache_paths(project)
                _, provenance, _ = inspect_cache(cache, sidecar, original_split)
                profile["check_cache"](project, baseline, provenance)
                if not smoke and not complete:
                    profile["gate"](project, implementation_digest(REPO, extra), params, provenance)
        if smoke:
            cache, sidecar = cache_paths(project)
            yaml = stage_cache(cache, sidecar, original_split, work / "dataset",
                               subset_dir=split, subset_counts=tuple(map(sum, profile["quotas"])) if profile else SMOKE_COUNTS)
        elif profile:
            yaml = stage_cache(cache, sidecar, original_split, work / "dataset")
        else:
            yaml = prepare_ssd(project, work, split, args.prepared)
        with stage("Dataset Check", "exact SSD image and label IDs"):
            verify_dataset(yaml.parent, groups)
        if not complete:
            if params["epochs"] != EPOCHS or params["optimizer"] != "AdamW" or params["mosaic"] != 0:
                raise ValueError("Unexpected E1 training settings")
            if not (run / "run_config.json").exists():
                event("[Training] TRAIN_PENDING")
            event("[Training] TRAIN_RUNNING")
            if smoke:
                params.update(epochs=1, batch=32 if profile else 4)
            model = profile["model"] if profile else e0["model"]
            event(f"[Training] {run.name} | {model} | {epochs} epoch(s) | local SSD")
            train_ssd(yaml, groups, manifest, run, work / "runs", params, implementation_digest(REPO, extra),
                      model=model, **({"confirm_batch": True} if profile and smoke else {}))
        run_analysis(run, split, groups, settings, baseline, yaml, raw, epochs=epochs, extra=extra)
    else:
        run_analysis(run, split, groups, settings, baseline, extra=extra)


if __name__ == "__main__":
    main()
