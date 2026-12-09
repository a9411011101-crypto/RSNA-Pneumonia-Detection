"""E1 archived-candidate Oracle, S3 and bounded rule pilot on Calibration."""
import argparse
import hashlib
import json
import math
from collections import Counter, defaultdict
from pathlib import Path
from time import perf_counter, process_time

from .analysis import publish_receipt, read_json, verified_receipt
from .dataset import sha256, write_json
from .e1 import REPO
from .e5_fusion import digest, guard, inputs
from .e5_holdout import diagnose, saved_or_run
from .progress import work_progress
from .rsna_ap import IOU_THRESHOLDS
from .rsna_reference import overlap
from .s1_localization import describe
from .s2_scaling import SIZES, evaluate, size_index, transitions


GRID = [
    {"name": "E1", "suppression": None, "rescue": None},
    *({"name": f"overlap-{iou}", "suppression": iou, "rescue": None} for iou in (.35, .45, .55, .65)),
    *({"name": f"rescue-{p}-{s}", "suppression": None, "rescue": [p, s]}
      for p in (.5, .75, .9) for s in (.05, .075)),
    *({"name": f"combined-{iou}-{p}", "suppression": iou, "rescue": [p, .075]}
      for iou in (.45, .55) for p in (.75, .9)),
]
CODE_FILES = ("e7_round1.py", "s2_scaling.py", "rsna_ap.py", "rsna_reference.py", "run.py", "e5_fusion.py",
              "e5_holdout.py", "leaderboard_audit.py", "s1_localization.py")


def maximum_matching(edges):
    """Map candidate to GT with augmenting paths, independent of ranking."""
    matched = {}

    def assign(g, visited):
        for p in edges[g]:
            if p in visited:
                continue
            visited.add(p)
            if p not in matched or assign(matched[p], visited):
                matched[p] = g
                return True
        return False

    for g in range(len(edges)):
        assign(g, set())
    return matched


def oracle_s3(rows, probs, cuts):
    coverage = {f"{t:.2f}": {s: Counter() for s in SIZES} for t in IOU_THRESHOLDS}
    assisted = {}
    features = defaultdict(lambda: defaultdict(list))
    overlap_bands = Counter()
    with work_progress("Oracle and S3", len(rows), unit="image") as advance:
        for row in rows:
            gt, boxes = row["gt"], row["predictions"]
            order = sorted((i for i, b in enumerate(boxes) if b[0] > .001),
                           key=lambda i: (-boxes[i][0], i))
            best = order[0] if order else None
            matrix = {i: [overlap(boxes[i][2:], g) for g in gt] for i in order}
            baseline, _, duplicates, _ = diagnose([(i, boxes[i]) for i in order if boxes[i][0] > .10], gt)
            if gt:
                for t in IOU_THRESHOLDS:
                    key = f"{t:.2f}"
                    edges = [[i for i in order if matrix[i][g] > t] for g in range(len(gt))]
                    assigned = maximum_matching(edges)
                    high = maximum_matching([[i for i in e if boxes[i][0] > .10] for e in edges])
                    for g, box in enumerate(gt):
                        cell = coverage[key][SIZES[size_index(box, cuts)]]
                        cell["gt"] += 1
                        cell["covered"] += bool(edges[g])
                        cell["baseline_score_covered"] += any(boxes[i][0] > .10 for i in edges[g])
                        cell["assigned_saved"] += g in assigned.values()
                        cell["assigned_baseline_score"] += g in high.values()
                    if key == "0.50":
                        # One deployable scoring function cannot use this GT filter.
                        # Evaluate the same chosen subset over all official IoUs below.
                        rank = sorted(assigned, key=lambda i: (-matrix[i][assigned[i]], i))
                        assisted[row["patientId"]] = [[1 - k/(len(rank)+1), *boxes[i][1:]]
                                                       for k, i in enumerate(rank)]
                for g, target in enumerate(gt):
                    if g not in baseline:
                        name = SIZES[size_index(target, cuts)]
                        low = any(matrix[i][g] >= .50 and boxes[i][0] <= .10 for i in order)
                        overlap_bands[name, "missing"] += 1
                        overlap_bands[name, "has_low_score_iou_ge_50"] += low
            for rank, i in enumerate(order, 1):
                s, _, x, y, w, h = boxes[i]
                neighbors = [overlap(boxes[i][2:], boxes[j][2:]) for j in order if i != j]
                label = ("matched" if i in baseline.values() else "duplicate" if i in duplicates else
                         "background" if not gt else "localized_low_score" if s <= .10 and
                         max(matrix[i], default=0) >= .50 else "other_positive")
                f = features[label]
                for name, value in {
                    "score": s, "rank": rank, "margin_from_top": boxes[best][0]-s,
                    "width": w, "height": h, "area_fraction": w*h/1024**2, "aspect": w/h,
                    "center_x_fraction": (x+w/2)/1024, "center_y_fraction": (y+h/2)/1024,
                    "touches_border": int(x == 0 or y == 0 or x+w == 1024 or y+h == 1024),
                    "max_neighbor_iou": max(neighbors, default=0),
                    "neighbors_iou_ge_30": sum(v >= .30 for v in neighbors),
                    "image_classification_score": probs[row["patientId"]],
                }.items():
                    f[name].append(value)
            advance()
    filtered = [{**r, "predictions": assisted.get(r["patientId"], [])} for r in rows]
    return {
        "strict_iou_candidate_coverage": coverage,
        "zero_point_50_gt_assisted_subset": evaluate(filtered, cuts)[0],
        "by_size_baseline_fn": {s: {k: overlap_bands[s, k] for k in
                                   ("missing", "has_low_score_iou_ge_50")} for s in SIZES},
        "candidate_features": {label: {k: describe(v) for k, v in columns.items()}
                               for label, columns in features.items()},
    }


def apply_rule(boxes, p, config):
    ordered = sorted(enumerate(boxes), key=lambda pair: (-pair[1][0], pair[0]))
    kept = []
    limit = config["suppression"]
    for i, box in ordered:
        if box[0] <= .10:
            break
        if limit is None or not any(overlap(box[2:], item[1][2:]) >= limit for item in kept):
            kept.append((i, box))
    rescue = config["rescue"]
    if rescue and not kept and p >= rescue[0]:
        candidate = next(((i, b) for i, b in ordered if rescue[1] < b[0] <= .10), None)
        if candidate:
            i, b = candidate
            kept.append((i, [math.nextafter(.10, math.inf), *b[1:]]))
    return kept


def go(result, baseline):
    return (result["ap"] > baseline["ap"] + 1e-12
            and result["recall"] >= baseline["recall"] - .01
            and (result["background_fp"] < baseline["background_fp"]
                 or result["duplicate_fp"] < baseline["duplicate_fp"]
                 or result["by_size"]["Small"]["tp"] > baseline["by_size"]["Small"]["tp"]))


def calculate(rows, probs, allowed, cuts, config):
    guard(rows, probs, allowed)
    transformed, duplicate_fp = [], 0
    reference, mapped, added_fp, removed_fp = set(), set(), 0, 0
    for row in rows:
        pid, gt, boxes = row["patientId"], row["gt"], row["predictions"]
        original = [(i, b) for i, b in enumerate(boxes) if b[0] > .10]
        kept = apply_rule(boxes, probs[pid], config)
        old, old_fp, _, _ = diagnose(original, gt)
        new, new_fp, duplicate, _ = diagnose(kept, gt)
        duplicate_fp += len(duplicate)
        added_fp += len(new_fp - old_fp)
        removed_fp += len(old_fp - new_fp)
        reference.update((pid, g, size_index(gt[g], cuts)) for g in old)
        mapped.update((pid, g, size_index(gt[g], cuts)) for g in new)
        transformed.append({**row, "predictions": [b for _, b in kept]})
    report, matched = evaluate(transformed, cuts)
    if mapped != matched:
        raise ValueError("Diagnostic matching disagrees with evaluator")
    return {**report, "duplicate_fp": duplicate_fp, "new_fp": added_fp, "removed_fp": removed_fp,
            "background_fp_per_image": report["background_fp"]/sum(not r["gt"] for r in rows),
            "f1": 2*report["tp"]/(2*report["tp"]+report["fp"]+report["fn"]),
            "transitions": transitions(reference, mapped)}


def run(archive, upper, split, classifier, output):
    start, cpu = perf_counter(), process_time()
    rows, probs, allowed, sources = inputs(archive, upper, split, classifier)
    s1 = REPO / "results/S1/summary.json"
    raw = s1.read_bytes()
    record = read_json(s1.parent / "manifest.json")["files"][s1.name]
    canonical = next((data for data in (raw, raw.replace(b"\r\n", b"\n"))
                      if len(data) == record["bytes"] and
                      hashlib.sha256(data).hexdigest() == record["sha256"]), None)
    if canonical is None or json.loads(canonical)["sources"]["evaluation_manifest_sha256"] != sha256(upper):
        raise ValueError("Unverified S1 size cutoffs")
    cuts = json.loads(canonical)["gt_area_tertile_cutoffs_px2"]
    sources["size_reference_sha256"] = record["sha256"]
    protocol = {
        "run_id": "e7-round1-e1-rules-v1", "partition": "calibration", "rows": len(rows),
        "baseline_confidence_strict_gt": .10, "saved_candidate_floor": .001, "nms_iou": .70,
        "max_det": 300, "coordinate_space": "1024px native XYWH", "gt_size_cutoffs": cuts,
        "sources": sources, "grid": GRID,
        "source_code": {name: sha256(Path(__file__).with_name(name)) for name in CODE_FILES},
        "go_rule": "AP gain >1e-12, recall loss <= .01, fewer background/duplicate FP or more Small TP",
        "tie_order": "AP, background FP, Small TP, original grid index",
    }
    output.mkdir(parents=True, exist_ok=True)
    saved_or_run(output / "protocol.json", digest(protocol), lambda: protocol)
    key = digest(protocol)
    results = []
    with work_progress("Calibration search", len(GRID), unit="policy") as advance:
        for i, cfg in enumerate(GRID):
            def build():
                start_policy = perf_counter()
                metrics = calculate(rows, probs, allowed, cuts, cfg)
                return {"policy": cfg, "metrics": metrics, "seconds": perf_counter()-start_policy}
            result = saved_or_run(output / f"policy-{i:02d}.json", key, build)
            results.append(result)
            advance(policy=cfg["name"], ap=f"{result['metrics']['ap']:.6f}")
            if i == 0:
                baseline = result["metrics"]
                if not math.isclose(baseline["ap"], .17666798633105518, rel_tol=0, abs_tol=1e-12):
                    raise ValueError("E1 Calibration baseline did not reproduce")
    diagnostics = saved_or_run(output / "diagnostics.json", key, lambda: oracle_s3(rows, probs, cuts))
    for r in results:
        r["go"] = go(r["metrics"], baseline)
    eligible = [r for r in results if r["go"]]
    selected = min(eligible, key=lambda r: (-r["metrics"]["ap"], r["metrics"]["background_fp"],
                                           -r["metrics"]["by_size"]["Small"]["tp"],
                                           GRID.index(r["policy"])), default=None)
    report = {"protocol": protocol, "diagnostics": diagnostics, "calibration": results,
              "selected": selected, "holdout_access": "scoring not invoked",
              "invocation_wall_seconds": perf_counter()-start, "invocation_cpu_seconds": process_time()-cpu}
    write_json(output / "summary.json", report)
    publish_receipt(output, "manifest.json", [output / "summary.json"], {"protocol_sha256": key})
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for flag in ("archive", "upper", "split", "classifier", "output"):
        parser.add_argument("--" + flag, type=Path, required=True)
    args = parser.parse_args()
    run(**vars(args))
