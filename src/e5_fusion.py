"""Authorized E5-C calibration search. No held-out scoring entry point."""
import argparse
import csv
import hashlib
import io
import json
import math
import platform
from itertools import product
from pathlib import Path
from time import perf_counter, process_time
from zipfile import ZipFile

from .analysis import read_json
from .dataset import atomic_output, sha256, write_json
from .e1 import REPO
from .e3 import operation
from .e5_classifier import validate_scores
from .leaderboard_audit import load_reference
from .progress import event, remaining_time, run_log, stage, work_progress
from .rsna_ap import score
from .run import box_assignments
from .s2_scaling import split_rows

PROTOCOL = "cac664f9934e41ee8bd5367b91d47fa7392ab2e8"
FLOOR = .001
MIN_RECALL = .5009717868338558
METHODS = ("D0", "D1", "F1", "F2", "F3")
COMMON = (.05, .075, .10, .125, .15)
GATES = (.25, .50, .75)
GRID = [
    ("D0", {"t": .10}),
    *(("D1", {"t": t}) for t in (.001, .01, .025, .04, .05, .06, .075, .09, .10, .11, .125, .15, .20, .30, .50)),
    *(("F1", {"t": t, "g": g}) for t, g in product(COMMON, GATES)),
    *(("F2", {"t": t, "w": w}) for t, w in product(COMMON, (.05, .10, .20))),
    *(("F3", {"low": low, "high": high, "g": g})
      for (low, high), g in product(((.05, .10), (.075, .10), (.075, .125), (.10, .125), (.10, .15)), GATES)),
]


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, allow_nan=False).encode()).hexdigest()


def accepted(boxes, p, method, cfg):
    """Return (original index, scoring box) in original order for stable ties."""
    if method not in METHODS:
        raise ValueError("Unknown method")
    if method == "F1" and p < cfg["g"]:
        return []
    threshold = (cfg["low"] if p >= cfg["g"] else cfg["high"]) if method == "F3" else cfg["t"]
    result = []
    for i, box in enumerate(boxes):
        s = box[0]
        q = (1 - cfg["w"]) * s + cfg["w"] * p if method == "F2" else s
        if q > threshold:
            result.append((i, [q, *box[1:]]))
    return result


def inputs(archive, upper, private_split, classifier_zip):
    report_path = REPO / "results/E5/report-manifest.json"
    report = read_json(report_path)
    if report["status"] != "COMPLETED" or report["audit"]["independent_e1_train_membership"] != "PASS":
        raise ValueError("E5-B acceptance is incomplete")
    classifier_hash = sha256(classifier_zip)
    if classifier_hash != report["source_zip_sha256"]:
        raise ValueError("E5-B private ZIP differs from the accepted archive")
    with ZipFile(classifier_zip) as bundle:
        def member(name, field):
            matches = [entry for entry in bundle.namelist() if Path(entry).name == name]
            if len(matches) != 1:
                raise ValueError(f"Missing or repeated E5-B archive member: {name}")
            data = bundle.read(matches[0])
            if hashlib.sha256(data).hexdigest() != report[field]:
                raise ValueError(f"E5-B SHA-256 mismatch: {name}")
            return data

        manifest = json.loads(member("prediction_manifest.json", "prediction_manifest_sha256"))
        frozen = json.loads(member("training_manifest.json", "training_manifest_sha256"))
        raw = member("classification_scores.csv", "classification_scores_sha256")
    expected = {"rows": 5337, "inference": "FP32", "checkpoint_sha256": report["best_checkpoint_sha256"],
                "scores_sha256": report["classification_scores_sha256"],
                "training_manifest_sha256": report["training_manifest_sha256"],
                "e1_evaluation_manifest_sha256": sha256(upper), "e3_split_sha256": sha256(private_split),
                "preprocessing": frozen["configuration"]["preprocessing"]}
    if (frozen["status"] != "FROZEN" or frozen["files"]["best.pt"] != expected["checkpoint_sha256"]
            or any(manifest.get(key) != value for key, value in expected.items())):
        raise ValueError("Frozen classifier provenance differs")
    rows, best = load_reference(None, archive, upper)
    candidate_count = sum(len(row["predictions"]) for row in rows)
    if candidate_count != 96036 or any(len(row["predictions"]) > 300 or any(
            len(box) != 6 or not all(map(math.isfinite, box)) or not FLOOR <= box[0] <= 1
            or box[2] < 0 or box[3] < 0 or box[4] <= 0 or box[5] <= 0
            or box[2] + box[4] > 1024 or box[3] + box[5] > 1024 for box in row["predictions"]) for row in rows):
        raise ValueError("Unexpected E1 candidate count, score or native coordinates")
    calibration, held_out = split_rows(rows, private_split, upper, best)
    roles = {r["patientId"]: role for role, items in (("calibration", calibration), ("holdout", held_out))
             for r in items}
    raw_scores = list(csv.DictReader(io.StringIO(raw.decode())))
    if any(row["split"] != roles.get(row["patientId"]) or row["checkpoint_sha256"] != expected["checkpoint_sha256"]
           or row["preprocessing_id"] != expected["preprocessing"] for row in raw_scores):
        raise ValueError("E5-B score row provenance or partition mismatch")
    values = [(r["patientId"], None, float(r["logit"]), float(r["lung_opacity_score"])) for r in raw_scores]
    validate_scores(values, roles)
    allowed = {r["patientId"] for r in calibration}
    probabilities = {pid: p for pid, _, _, p in values if pid in allowed}
    sources = {"e1_archive_sha256": sha256(archive), "e1_manifest_sha256": sha256(upper),
               "e1_checkpoint_sha256": best,
               "e1_predictions_sha256": read_json(upper)["files"]["evaluation/predictions.jsonl"]["sha256"],
               "e3_split_sha256": sha256(private_split), "e5b_zip_sha256": classifier_hash,
               "e5b_report_sha256": sha256(report_path), **expected}
    return calibration, probabilities, allowed, sources


def guard(rows, probabilities, allowed):
    if len(rows) != len(allowed) or {r["patientId"] for r in rows} != allowed or probabilities.keys() != allowed:
        raise ValueError("Scoring is restricted to the full verified Calibration set")


def hits(indexed, gt):
    matches = box_assignments([(box[0], box[2:]) for _, box in indexed], gt, .50)
    return {target: indexed[i][0] for i, target, _ in matches if target is not None}


def evaluate(rows, probabilities, allowed, method, config):
    guard(rows, probabilities, allowed)
    selected = []
    changes = dict(added_boxes=0, removed_boxes=0, low_confidence_tp=0, gained_gt=0, lost_gt=0,
                   f2_reordered_images=0, f2_order_gained_gt=0, f2_order_lost_gt=0,
                   f2_order_reassigned_gt=0)
    for row in rows:
        boxes, gt = row["predictions"], row["gt"]
        baseline = [(i, box) for i, box in enumerate(boxes) if box[0] > .10]
        kept = accepted(boxes, probabilities[row["patientId"]], method, config)
        before, after = {i for i, _ in baseline}, {i for i, _ in kept}
        changes["added_boxes"] += len(after - before)
        changes["removed_boxes"] += len(before - after)
        if gt:
            old_hits, new_hits = hits(baseline, gt), hits(kept, gt)
            changes["gained_gt"] += len(new_hits.keys() - old_hits.keys())
            changes["lost_gt"] += len(old_hits.keys() - new_hits.keys())
            changes["low_confidence_tp"] += sum(boxes[i][0] <= .10 for i in new_hits.values())
        if method == "F2":
            original_order = [(i, boxes[i]) for i, _ in kept]
            changes["f2_reordered_images"] += (
                [i for i, _ in sorted(original_order, key=lambda item: -item[1][0])]
                != [i for i, _ in sorted(kept, key=lambda item: -item[1][0])])
            if gt:
                old_order_hits = hits(original_order, gt)
                changes["f2_order_gained_gt"] += len(new_hits.keys() - old_order_hits.keys())
                changes["f2_order_lost_gt"] += len(old_order_hits.keys() - new_hits.keys())
                changes["f2_order_reassigned_gt"] += sum(new_hits[k] != old_order_hits[k]
                                                         for k in new_hits.keys() & old_order_hits.keys())
        selected.append({**row, "predictions": [box for _, box in kept]})
    diagnostics = operation(selected, 0, floor=0, nms_iou=.70)
    ap = score(selected, 0)
    return {"ap": ap["mean_image_ap"], "iou_ap": ap["mean_image_precision_by_iou"],
            **{k: v for k, v in diagnostics.items() if k not in ("confidence", "nms_iou")},
            "scored_images": ap["scored_images"], "prediction_count": ap["submitted_boxes"],
            "feasible": diagnostics["recall"] >= MIN_RECALL, **changes}


def choose(results):
    feasible = [row for row in results if row["feasible"]]
    if not feasible:
        return None
    best = max(row["ap"] for row in feasible)
    return min((row for row in feasible if best - row["ap"] <= 1e-12),
               key=lambda row: (row["background_fp_per_image"], -row["recall"], row["index"]))


def decisions(records):
    choices = {m: choose([r for r in records if r["method"] == m]) for m in METHODS}
    primary = choose([choices[m] for m in METHODS[2:] if choices[m] is not None])
    freeze_point = lambda r: {k: r[k] for k in ("index", "method", "parameters", "configuration_sha256")} if r else None
    return {"arms": {m: freeze_point(r) for m, r in choices.items()},
            "infeasible_arms": [m for m in METHODS if choices[m] is None],
            "primary_fusion": freeze_point(primary),
            "primary_comparisons": ["primary_fusion_minus_D0", "primary_fusion_minus_D1"],
            "secondary_comparisons": ["D1_minus_D0", "other_feasible_frozen_arms_vs_D0_and_D1"]}


def run_groups(root, provenance, calculate):
    records = []
    config_path = root / "search_protocol.json"
    if config_path.exists():
        if read_json(config_path) != provenance:
            raise ValueError("Search inputs or implementation changed; preserve this run")
    else:
        if (root / "groups").exists():
            raise ValueError("Search receipts exist without their source protocol")
        write_json(config_path, provenance)
    begin = perf_counter()
    with work_progress("E5-C Calibration", len(GRID), unit="setting") as advance:
        for i, (method, parameters) in enumerate(GRID, 1):
            path = root / "groups" / f"{i:02}.json"
            meta = {"index": i, "method": method, "parameters": parameters,
                    "configuration_sha256": digest([provenance, i, method, parameters])}
            before = perf_counter()
            event(f"[Calibration] {i}/{len(GRID)} {method} {parameters}")
            if path.exists():
                saved = read_json(path)
                record = saved["result"]
                if saved["sha256"] != digest(record) or any(record[k] != v for k, v in meta.items()):
                    raise ValueError(f"Invalid group checkpoint {i}")
                status = "verified/reused"
            else:
                record = {**meta, **calculate(method, parameters), "seconds": perf_counter() - before}
                write_json(path, {"result": record, "sha256": digest(record)})
                if read_json(path) != {"result": record, "sha256": digest(record)}:
                    raise ValueError(f"Group checkpoint write failed verification: {i}")
                status = "saved/verified"
            records.append(record)
            best = choose([r for r in records if r["method"] == method])
            elapsed = perf_counter() - begin
            eta = remaining_time([r["seconds"] for r in records], len(GRID) - i)
            event(f"[Calibration] {i}/{len(GRID)} {i/len(GRID):.1%} {status} | elapsed={elapsed:.2f}s "
                  f"| ETA={eta:.2f}s | setting={record['seconds']:.3f}s | AP={record['ap']:.9f} "
                  f"| R={record['recall']:.9f} P={record['precision']:.9f} "
                  f"FP={record['fp']} FN={record['fn']} feasible={record['feasible']} "
                  f"| best {method}={best['parameters'] if best else 'no feasible point'}")
            advance(method=method, AP=f"{record['ap']:.4f}", recall=f"{record['recall']:.4f}")
    return records


def verify_freeze(output):
    manifest = read_json(output / "freeze_manifest.json")
    protocol = read_json(output / "search_protocol.json")
    checked = ("search_protocol.json", "calibration_results.json", "calibration_sweep.csv")
    if (manifest["holdout_status"] != "LOCKED_NOT_EVALUATED"
            or manifest["files"] != {name: sha256(output / name) for name in checked}):
        raise ValueError("Freeze receipt failed")
    records = read_json(output / "calibration_results.json")
    if len(records) != len(GRID) or any(
            (r["index"], r["method"], r["parameters"], r["configuration_sha256"])
            != (i, m, p, digest([protocol, i, m, p]))
            or r["feasible"] != (r["recall"] >= MIN_RECALL)
            for i, ((m, p), r) in enumerate(zip(GRID, records), 1)):
        raise ValueError("Grid or feasibility mismatch")
    if manifest["selection"] != decisions(records):
        raise ValueError("Freeze selections do not follow the approved protocol")
    return manifest


def search(args):
    start = perf_counter()
    cpu_start = process_time()
    with stage("Source and D0 parity"):
        rows, probabilities, allowed, sources = inputs(args.archive, args.receipt, args.split, args.classifier_zip)
        e3 = read_json(REPO / "results/E3/selection.json")
        baseline = operation(rows, .10, floor=FLOOR, nms_iou=.70)
        if baseline != e3["baseline"]["E1"] or e3["minimum_recall"] != MIN_RECALL:
            raise ValueError("D0 does not match the archived E3 Calibration baseline")
        for row in rows:
            for m in ("D0", "D1"):
                kept = accepted(row["predictions"], probabilities[row["patientId"]], m, {"t": .10})
                if [b for _, b in kept] != [b for b in row["predictions"] if b[0] > .10]:
                    raise ValueError("D0/D1 parity failed")
        d0 = evaluate(rows, probabilities, allowed, "D0", {"t": .10})
        if d0["ap"] != score(rows, .10)["mean_image_ap"] or any(
                d0[k] != v for k, v in baseline.items() if k not in ("confidence", "nms_iou")):
            raise ValueError("D0 scorer parity failed")
        implementation = {name: sha256(REPO / "src" / name) for name in
                          ("e5_fusion.py", "rsna_ap.py", "run.py", "e3.py", "s2_scaling.py",
                           "leaderboard_audit.py", "e5_classifier.py")}
        provenance = {"sources": sources, "implementation": implementation, "approved_commit": PROTOCOL,
                      "grid_sha256": digest(GRID), "recall_floor": MIN_RECALL,
                      "environment": {"python": platform.python_version(), "platform": platform.system()},
                      "partition": "calibration", "rows": len(rows), "held_out_scoring": False}
    output = args.output
    if (output / "freeze_manifest.json").exists():
        if read_json(output / "search_protocol.json") != provenance:
            raise ValueError("Existing freeze uses different sources or implementation")
        return verify_freeze(output)
    with run_log(output / "logs"), stage("Calibration search"):
        records = run_groups(output, provenance, lambda m, p: d0 if p == {"t": .10} and m in ("D0", "D1")
                             else evaluate(rows, probabilities, allowed, m, p))
    with stage("Save and verify freeze"):
        write_json(output / "calibration_results.json", records)
        fields = ["index", "method", "parameters", "configuration_sha256", *[f"iou_{x}" for x in records[0]["iou_ap"]],
                  *[k for k in records[0] if k not in {"index", "method", "parameters", "configuration_sha256", "iou_ap"}]]
        with atomic_output(output / "calibration_sweep.csv") as path, path.open("w", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, fields, lineterminator="\n")
            writer.writeheader()
            for r in records:
                row = {k: v for k, v in r.items() if k != "iou_ap"}
                writer.writerow({**row, "parameters": json.dumps(r["parameters"], sort_keys=True),
                                 **{f"iou_{k}": v for k, v in r["iou_ap"].items()}})
        try:
            import psutil
            peak = getattr(psutil.Process().memory_info(), "peak_wset", None)
        except (ImportError, OSError):
            peak = None
        freeze = {"holdout_status": "LOCKED_NOT_EVALUATED", "selection": decisions(records),
                  "files": {name: sha256(output / name) for name in
                            ("search_protocol.json", "calibration_results.json", "calibration_sweep.csv")},
                  "runtime": {"invocation_seconds_before_freeze_verify": perf_counter() - start,
                              "cpu_seconds": process_time() - cpu_start,
                              "peak_working_set_bytes": peak,
                              "settings_seconds_sum": sum(r["seconds"] for r in records),
                              "d0_and_d1_010_reuse_preflight": True},
                  "bootstrap_plan": {"draws": 20000, "seed": 42, "primary_ci": .95,
                                     "bonferroni_sensitivity_ci": .975, "status": "NOT_EXECUTED"}}
        write_json(output / "freeze_manifest.json", freeze)
        return verify_freeze(output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("search", "verify"))
    for name in ("archive", "receipt", "split", "classifier-zip", "output"):
        parser.add_argument("--" + name, type=Path, required=name == "output")
    args = parser.parse_args()
    if args.action == "search" and not all((args.archive, args.receipt, args.split, args.classifier_zip)):
        parser.error("search requires the four formal input files")
    result = search(args) if args.action == "search" else verify_freeze(args.output)
    print(json.dumps(result, indent=2), flush=True)


if __name__ == "__main__":
    main()
