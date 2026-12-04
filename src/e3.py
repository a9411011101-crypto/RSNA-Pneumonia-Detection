"""Read-only E3 input preflight and reusable calibration primitives."""
import argparse
import csv
import hashlib
import io
import json
from pathlib import Path
from zipfile import ZipFile

from .analysis import GROUPS, read_json
from .dataset import sha256
from .run import box_assignments

ROOT = Path(__file__).resolve().parents[1]
RUNS = {"E1": "e1_yolov8n_30ep_v1", "E2": "e2_yolov8s_30ep_v1"}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def checked_payload(archive, receipt, report):
    record = read_json(report)
    raw = receipt.read_bytes()
    if digest(raw) != record["source_receipts_sha256"]["evaluation_manifest.json"]:
        raise ValueError("Evaluation Manifest differs from the published SHA-256")
    manifest = json.loads(raw)
    settings = manifest["settings"]["evaluation"]
    if settings != record["evaluation_settings"] or settings["splits"] != record["split_hashes"]:
        raise ValueError("Evaluation settings or split differ from the formal run")
    with ZipFile(archive) as bundle:
        if len(bundle.namelist()) != len(set(bundle.namelist())):
            raise ValueError("Duplicate ZIP member")
        evidence = {}
        for name, expected in manifest["files"].items():
            data = bundle.read(name)
            if (len(data), digest(data)) != (expected["bytes"], expected["sha256"]):
                raise ValueError(f"Invalid evidence: {name}")
            evidence[name] = data
    predictions = evidence["evaluation/predictions.jsonl"]
    marker = json.loads(evidence["evaluation/predictions_manifest.json"])
    native = json.loads(evidence["evaluation/validation_manifest.json"])
    best = (record.get("checkpoint_sha256") or record["local_audit"]["checkpoint_sha256"])["weights/best.pt"]
    if (native["settings"]["best_sha256"] != best
            or marker["settings"] != {**settings, "best_sha256": best}
            or marker["files"]["predictions.jsonl"]["sha256"] != digest(predictions)
            or marker["files"]["predictions.jsonl"]["bytes"] != len(predictions)
            or native["sha256"] != digest(evidence["evaluation/yolo_metrics.csv"])):
        raise ValueError("Checkpoint or prediction provenance mismatch")
    rows = [json.loads(line) for line in predictions.splitlines()]
    if len(rows) != settings["validation_images"] or len({r["patientId"] for r in rows}) != len(rows):
        raise ValueError("Invalid validation image count or duplicate patient IDs")
    per_image = list(csv.DictReader(io.StringIO(evidence["evaluation/per_image.csv"].decode())))
    table = {r["patientId"]: (r["group"], int(r["n_gt"])) for r in per_image}
    if len(per_image) != len(table) or table != {r["patientId"]: (r["group"], len(r["gt"])) for r in rows}:
        raise ValueError("Per-image evidence differs from saved predictions")
    return rows, settings, best


def paired_partitions(rows, seed=42):
    """Deterministic 50/50 split, stratified by the three formal image groups."""
    calibration, evaluation = set(), set()
    if any(row["group"] not in GROUPS for row in rows) or len({r["patientId"] for r in rows}) != len(rows):
        raise ValueError("Invalid image group or duplicate patient ID")
    for group in GROUPS:
        ids = [row["patientId"] for row in rows if row["group"] == group]
        ids.sort(key=lambda patient: (digest(f"E3:{seed}:{patient}".encode()), patient))
        pivot = len(ids) // 2
        calibration.update(ids[:pivot])
        evaluation.update(ids[pivot:])
    return calibration, evaluation


def operation(rows, confidence, *, floor, nms_iou):
    """Compute fixed post-NMS diagnostics using the E1/E2 matching rule."""
    if not 0 <= floor <= confidence <= 1:
        raise ValueError("Threshold falls outside saved candidate coverage")
    tp = fp = gt = background = background_fp = empty = unmatched = partial = positives = 0
    for row in rows:
        predictions = [(p[0], p[2:]) for p in row["predictions"] if p[0] > confidence]
        targets = row["gt"]
        matches = box_assignments(predictions, targets, .50)
        hits = sum(target is not None for _, target, _ in matches)
        tp += hits
        fp += len(predictions) - hits
        gt += len(targets)
        if not targets:
            background += 1
            background_fp += len(predictions)
        else:
            positives += 1
            empty += not predictions
            unmatched += bool(predictions) and hits == 0
            partial += 0 < hits < len(targets)
    if not gt or not background:
        raise ValueError("Both positive and background images are required")
    return {"confidence": confidence, "nms_iou": nms_iou, "tp": tp, "fp": fp, "fn": gt-tp,
            "recall": tp/gt, "precision": tp/(tp+fp) if tp+fp else 0,
            "f1": 2*tp/(tp+fp+gt), "background_fp_per_image": background_fp/background,
            "positive_images": positives, "positive_no_prediction": empty,
            "positive_unmatched": unmatched, "positive_partial_match": partial}


def select_operation(candidates, minimum_recall):
    if not 0 < minimum_recall <= 1:
        raise ValueError("Explicit minimum recall must be in (0, 1]")
    feasible = [row for row in candidates if row["recall"] >= minimum_recall]
    return min(feasible, key=lambda r: (r["background_fp_per_image"], -r["recall"], -r["precision"],
                                       r["nms_iou"], r["confidence"]), default=None)


def preflight(inbox):
    inputs = {}
    for experiment, run in RUNS.items():
        directory = inbox / experiment
        report = ROOT / "results" / experiment / "report-manifest.json"
        if read_json(report)["run_id"] != run:
            raise ValueError(f"Unexpected formal Run ID: {experiment}")
        archive, = directory.rglob("evaluation-*.zip")
        receipt, = directory.rglob("evaluation_manifest.json")
        rows, settings, best = checked_payload(archive, receipt, report)
        weights = [p for p in directory.rglob("best*.pt") if sha256(p) == best]
        print(f"{run}: {len(rows)} rows, floor={settings['floor']}, "
              f"post-NMS IoU={settings['nms_iou']}, verified local weight={bool(weights)}")
        inputs[experiment] = (rows, settings)
    first, second = inputs.values()
    if first[1] != {k: v for k, v in second[1].items() if k != "experiment"}:
        raise ValueError("Inconsistent E1/E2 diagnostic settings")
    identity = lambda rows: {r["patientId"]: (r["group"], r["gt"]) for r in rows}
    if identity(first[0]) != identity(second[0]) or sum(len(r["gt"]) for r in first[0]) != 1898:
        raise ValueError("E1/E2 validation patient IDs, group or GT do not agree")
    calibration, evaluation = paired_partitions(first[0])
    print(f"Verified paired validation: 5337 images, 1898 GT; proposed split {len(calibration)}/{len(evaluation)}")
    print("Preflight only: no threshold sweep, inference or output files")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["preflight"])
    parser.add_argument("--inbox", type=Path, default=ROOT / "_inbox")
    preflight(parser.parse_args().inbox)
