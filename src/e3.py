"""Read-only E3 input preflight and reusable calibration primitives."""
import argparse
import csv
import hashlib
import io
import json
from pathlib import Path
from zipfile import ZipFile

from .analysis import GROUPS, publish_receipt, read_json, save_rows, verified_receipt
from .dataset import atomic_output, sha256, write_json
from .progress import event, run_log, stage
from .run import box_assignments

ROOT = Path(__file__).resolve().parents[1]
RUNS = {"E1": "e1_yolov8n_30ep_v1", "E2": "e2_yolov8s_30ep_v1"}
GRID = (.001, *(i / 100 for i in range(1, 51)))
BASELINE = .10
NMS = .70
TOLERANCE = .010
PUBLIC_FILES = ("calibration_sweep.csv", "selection.json", "results.json", "recall_vs_background_fp.png")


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
            "images": positives+background, "background_images": background, "gt_boxes": gt,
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
    sources = {}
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
        sources[experiment] = {"run_id": run, "evaluation_manifest_sha256": sha256(receipt),
                               "predictions_sha256": read_json(receipt)["files"]["evaluation/predictions.jsonl"]["sha256"],
                               "best_sha256": best, "splits": settings["splits"]}
    first, second = inputs.values()
    if first[1] != {k: v for k, v in second[1].items() if k != "experiment"}:
        raise ValueError("Inconsistent E1/E2 diagnostic settings")
    identity = lambda rows: {r["patientId"]: (r["group"], r["gt"]) for r in rows}
    if identity(first[0]) != identity(second[0]) or sum(len(r["gt"]) for r in first[0]) != 1898:
        raise ValueError("E1/E2 validation patient IDs, group or GT do not agree")
    calibration, evaluation = paired_partitions(first[0])
    if (len(calibration), len(evaluation)) != (2668, 2669) or first[1]["nms_iou"] != NMS:
        raise ValueError("Inputs do not match the approved Phase 1 protocol")
    print(f"Verified paired validation: 5337 images, 1898 GT; proposed split {len(calibration)}/{len(evaluation)}")
    return inputs, sources, calibration, evaluation


def calibrate(rows):
    sweeps = {name: [operation(items, threshold, floor=GRID[0], nms_iou=NMS) for threshold in GRID]
              for name, items in rows.items()}
    baseline = {name: next(row for row in sweep if row["confidence"] == BASELINE)
                for name, sweep in sweeps.items()}
    minimum = baseline["E1"]["recall"] - TOLERANCE
    chosen = {name: select_operation(sweep, minimum) for name, sweep in sweeps.items()}
    return sweeps, {"minimum_recall": minimum, "tolerance": TOLERANCE,
                    "baseline": baseline, "selected": chosen}


def evaluate(rows, selection):
    minimum = selection["minimum_recall"]
    results = {}
    for name, items in rows.items():
        selected = selection["selected"][name]
        held = operation(items, selected["confidence"], floor=GRID[0], nms_iou=NMS) if selected else None
        baseline = operation(items, BASELINE, floor=GRID[0], nms_iou=NMS)
        results[name] = {"baseline": baseline, "baseline_meets_recall": baseline["recall"] >= minimum,
                         "selected": held, "selected_meets_recall": held["recall"] >= minimum if held else None}
    return results


def comparison_plot(output, sweeps, selection, held):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, axes = plt.subplots(1, 2, figsize=(12, 6), sharex=True, sharey=True)
    for ax, phase in zip(axes, ("Calibration", "Held-out evaluation"), strict=True):
        ax.axvline(selection["minimum_recall"], linestyle="--", color=".45", label="Minimum recall")
        for name, color in (("E1", "#d07738"), ("E2", "#24668a")):
            if phase == "Calibration":
                rows = sweeps[name]
                ax.plot([r["recall"] for r in rows], [r["background_fp_per_image"] for r in rows],
                        color=color, alpha=.6, label=f"{name} sweep")
                reference, chosen = selection["baseline"][name], selection["selected"][name]
            else:
                reference, chosen = held[name]["baseline"], held[name]["selected"]
            for point, marker, label in ((reference, "o", "baseline"), (chosen, "D", "selected")):
                if point:
                    ax.scatter(point["recall"], point["background_fp_per_image"], marker=marker,
                               facecolors="none" if label == "baseline" else color, edgecolors=color, s=65,
                               label=f"{name} {label} (conf > {point['confidence']:g})", zorder=3)
        ax.set(title=phase, xlabel="Box recall", ylabel="Background FP boxes per image")
        ax.legend(fontsize=8)
        ax.grid(alpha=.2)
    fig.suptitle("E3 Phase 1 | Recall vs background FP/image")
    fig.text(.5, .02, "Fixed post-NMS candidates: NMS IoU 0.70 | Matching IoU ≥ 0.50 | One-to-one", ha="center")
    fig.tight_layout(rect=(0, .045, 1, .94))
    with atomic_output(output) as pending:
        fig.savefig(pending, dpi=220, format="png")
    plt.close(fig)


def phase1(inbox, output):
    # A new output directory preserves all prior runs, including partial runs.
    output.mkdir(parents=True, exist_ok=False)
    with run_log(output / "logs"):
        with stage("Source verification"):
            inputs, sources, calibration, held_ids = preflight(inbox)
        partitions = {"calibration": sorted(calibration), "held_out": sorted(held_ids)}
        write_json(output / "private_split.json", partitions)
        metadata = {"protocol": "e3_confidence_phase1_v1", "sources": sources,
                    "split_counts": {key: len(ids) for key, ids in partitions.items()},
                    "private_split_sha256": sha256(output / "private_split.json"),
                    "implementation_sha256": {name: sha256(ROOT/name)
                                              for name in ("src/e3.py", "src/run.py", "src/analysis.py", "src/dataset.py")},
                    "grid": list(GRID), "baseline_confidence": BASELINE,
                    "nms_iou": NMS, "match_iou": .50, "recall_tolerance": TOLERANCE}
        with stage("Calibration"):
            calibration_rows = {name: [r for r in rows if r["patientId"] in calibration]
                                for name, (rows, _) in inputs.items()}
            sweeps, selection = calibrate(calibration_rows)
            records = [{"model": name, **row, "meets_recall": row["recall"] >= selection["minimum_recall"]}
                       for name, rows in sweeps.items() for row in rows]
            save_rows(output / "calibration_sweep.csv", list(records[0]), records)
            write_json(output / "selection.json", selection)
            event("Calibration selection frozen to selection.json")
        with stage("Held-out evaluation", "baseline and frozen operations only"):
            held_rows = {name: [r for r in rows if r["patientId"] in held_ids]
                         for name, (rows, _) in inputs.items()}
            frozen = read_json(output / "selection.json")
            held = evaluate(held_rows, frozen)
            write_json(output / "results.json", {"calibration": frozen, "held_out": held})
            comparison_plot(output / PUBLIC_FILES[-1], sweeps, frozen, held)
        with stage("Manifest verification"):
            publish_receipt(output, "manifest.json", [output / name for name in PUBLIC_FILES], metadata)
            if not verified_receipt(output, "manifest.json", metadata, PUBLIC_FILES):
                raise ValueError("Public results failed manifest verification")
            write_json(output / "private_receipt.json",
                       {"manifest_sha256": sha256(output / "manifest.json"),
                        "private_split_sha256": metadata["private_split_sha256"]})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["preflight", "phase1"])
    parser.add_argument("--inbox", type=Path, default=ROOT / "_inbox")
    parser.add_argument("--output", type=Path, help="New private output directory for Phase 1")
    args = parser.parse_args()
    if args.mode == "preflight":
        preflight(args.inbox)
    elif not args.output:
        parser.error("phase1 requires --output")
    else:
        phase1(args.inbox, args.output)
