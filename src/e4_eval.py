"""Evaluate verified final E4 checkpoints and compare paired internal Validation."""
import argparse
import json
import tempfile
from pathlib import Path

from .analysis import prediction_evidence, publish_receipt, read_csv, read_json, verified_receipt
from .dataset import LABEL_FILES, sha256, stage_cache, write_json
from .e1 import REPO, predictor, verify_evaluation_runtime
from .e3 import preflight
from .e4 import evaluate_predictions, formal_inputs
from .e4_train import ARMS, load, patient_digest, verify_formal
from .rsna_ap import IOU_THRESHOLDS, image_precision


def paired_intervals(models, draws=20000):
    import numpy as np

    indexes = {name: {r["patientId"]: r for r in rows} for name, rows in models.items()}
    reference = indexes["E1"]
    for name, rows in models.items():
        index = indexes[name]
        if len(index) != len(rows) or index.keys() != reference.keys() or any(
                (r["gt"], r["group"]) != (reference[key]["gt"], reference[key]["group"]) for key, r in index.items()):
            raise ValueError("Validation IDs, groups or GT differ")
    names = ("E1", *ARMS)
    groups = {}
    for key in sorted(reference):
        row = reference[key]
        values = []
        for name in names:
            p = [(b[0], b[2:]) for b in indexes[name][key]["predictions"] if b[0] > .10]
            ap = [image_precision(p, row["gt"], iou) for iou in IOU_THRESHOLDS]
            values.append((sum(v for v in ap if v is not None)/8, int(ap[0] is not None)))
        groups.setdefault(row["group"], []).append(values)
    strata = [np.asarray(groups[group]) for group in sorted(groups)]
    rng = np.random.default_rng(42)
    effects = []
    for _ in range(draws):
        sums = sum(a[rng.integers(len(a), size=len(a))].sum(axis=0) for a in strata)
        if (sums[:, 1] == 0).any():
            raise ValueError("Bootstrap draw has no eligible scoring images")
        e1, r, h = sums[:, 0]/sums[:, 1]
        effects.append((h-r, r-e1, h-e1))
    points = sum(a.sum(axis=0) for a in strata)
    e1, r, h = points[:, 0]/points[:, 1]
    bounds = np.quantile(effects, [.025, .975], axis=0).T
    return {name: {"delta": float(delta), "ci95": ci.tolist()} for name, delta, ci in zip(
        ("E4-H_minus_E4-R", "E4-R_minus_E1", "E4-H_minus_E1"), (h-r, r-e1, h-e1), bounds, strict=True)}


def evaluate(project, inbox, work):
    import torch
    from ultralytics import YOLO

    if not work.is_relative_to(Path("/content")) or work.is_relative_to(Path("/content/drive")):
        raise ValueError("Use Colab SSD under /content outside Drive")
    root = (project / "E4/training/formal-e4-v1").resolve()
    if root.is_relative_to(REPO) or not root.is_relative_to(project.resolve()):
        raise ValueError("Use private external E4 storage")
    baseline, sources, _, _ = preflight(inbox)
    rows = {name: value[0] for name, value in baseline.items()}
    policy = read_json(REPO / "configs/E4.json")["evaluation"]
    _, weight, archive, sidecar, split, source = formal_inputs(project)
    split_rows = read_csv(split / "val_split.csv")
    if ({r["patientId"]: r["class"] for r in split_rows} !=
            {r["patientId"]: r["group"] for r in rows["E1"]}):
        raise ValueError("Drive Validation membership or groups differ from the verified baseline")
    verify_evaluation_runtime()
    protocols, checkpoints, training = {}, {}, {}
    for arm in ARMS:
        folder = root / arm
        protocol = read_json(folder / "protocol.json")
        plans = read_json(folder / "private_plan.json")
        if (not protocol["formal"] or protocol["arm"] != arm or protocol["run_id"] != root.name
                or protocol["source"] != source or patient_digest(plans) != protocol["plan_sha256"]
                or protocol["config_sha256"] != sha256(REPO / "configs/E4.json")):
            raise ValueError("Formal training provenance mismatch")
        protocols[arm] = protocol
        checkpoints[arm] = sha256(folder / "epoch-5.pt")
        training[arm] = verify_formal(folder, protocol, plans[arm])
    if any(protocols[ARMS[0]][k] != protocols[ARMS[1]][k] for k in
           ("plan_sha256", "budget", "mining_manifest_sha256", "code", "runtime")):
        raise ValueError("Formal arms do not share a common experiment")
    output = root / "evaluation"
    output.mkdir(exist_ok=True)
    settings = {"protocol": policy, "baseline": sources, "checkpoints": checkpoints,
                "implementation_sha256": sha256(Path(__file__))}
    protocol_file = output / "protocol.json"
    if protocol_file.exists() and read_json(protocol_file) != settings:
        raise ValueError("Preserve existing evaluation with differing provenance")
    if (output / "manifest.json").exists():
        if not verified_receipt(output, "manifest.json", settings, ["summary.json"]):
            raise ValueError("Existing evaluation summary is damaged")
        return read_json(output / "summary.json")
    write_json(protocol_file, settings)
    yaml = stage_cache(archive, sidecar, split, work / "dataset")
    ids = [r["patientId"] for r in split_rows]
    source_csv = project / "stage_2" / LABEL_FILES[0]
    report = {}
    for arm in ARMS:
        folder = output / arm
        folder.mkdir(exist_ok=True)
        checkpoint = load(root / arm, "epoch-5", protocols[arm])
        model = YOLO(str(weight)).model
        model.load_state_dict(checkpoint["model"])
        with tempfile.TemporaryDirectory(dir=work) as temp:
            path = Path(temp) / "final.pt"
            torch.save({"model": model.cpu().float()}, path)
            evidence = {"evaluation": settings, "arm": arm}
            rows[arm] = prediction_evidence(folder, ids, evidence,
                                            predictor(path, yaml, split / "val_split.csv", source_csv,
                                                      {"floor": .001, "nms_iou": .70, "max_det": 300}))
            native = YOLO(str(path)).val(data=str(yaml), split="val", imgsz=512, batch=16, conf=.001,
                                         iou=.70, max_det=300, device=0, plots=False, project=temp)
        report[arm] = {"training": training[arm], "yolo_map50": float(native.box.map50),
                       "yolo_map50_95": float(native.box.map),
                       "native_speed_ms_per_image": {key: float(value) for key, value in native.speed.items()}}
    for name in sources:
        directory = REPO / "results" / name
        baseline_report = read_json(directory / "report-manifest.json")
        metrics_path = directory / "metrics.json"
        if sha256(metrics_path) != baseline_report["results"]["metrics.json"]["sha256"]:
            raise ValueError(f"{name} native metrics differ from the published digest")
        native = read_json(metrics_path)
        baseline_run = baseline_report["training_complete"]
        report[name] = {"yolo_map50": native["mAP50"], "yolo_map50_95": native["mAP50_95"],
                        "training": {"training_seconds": baseline_run["checkpointed_elapsed_seconds"],
                                     "peak_allocated_bytes": baseline_run["gpu_peak_allocated_bytes"]}}
    for name, evidence in rows.items():
        metrics = evaluate_predictions(evidence, policy)
        metrics["diagnostics"]["background_fp_images"] = metrics["primary_rsna"]["background_images_with_predictions"]
        report[name].update(metrics)
    summary = {"models": report, "paired_bootstrap": paired_intervals(rows),
               "bootstrap_draws": 20000, "bootstrap_seed": 42,
               "scope": "Internal Validation, fixed checkpoints and within-group paired patient resampling"}
    write_json(output / "summary.json", summary)
    publish_receipt(output, "manifest.json", [output / "summary.json"], settings)
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", required=True, type=Path)
    parser.add_argument("--inbox", required=True, type=Path, help="Private E1/E2 evaluation ZIPs and upper manifests")
    parser.add_argument("--work", type=Path, default=Path("/content/rsna_e4_smoke"))
    args = parser.parse_args()
    print(json.dumps(evaluate(args.project.resolve(), args.inbox, args.work.resolve()), indent=2))
