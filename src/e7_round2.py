"""Verified archived E1/E4-H fusion on Calibration and a separately frozen Holdout."""
import argparse
import hashlib
import json
import math
from collections import defaultdict
from itertools import product
from pathlib import Path
from time import perf_counter
from zipfile import ZipFile

from .analysis import publish_receipt, read_json, read_predictions, verified_receipt
from .dataset import sha256, write_json
from .e1 import REPO
from .e5_fusion import digest
from .e5_holdout import diagnose, saved_or_run
from .e7_confirm import BASELINE, DRAWS, SEED, verify_freeze
from .e7_round1 import apply_rule, go
from .leaderboard import E4_PROTOCOL_SHA
from .leaderboard_audit import load_reference
from .progress import event, work_progress
from .rsna_ap import IOU_THRESHOLDS, image_precision
from .rsna_reference import overlap
from .s2_scaling import evaluate, size_index, split_rows, transitions

RUN = "e7-round2-e1-e4h-v1"
CONF = .10
GRID = [
    {"method": "E1"}, {"method": "E4-H"}, {"method": "E7-R1"},
    *({"method": "A", "suppression": t} for t in (.60, .66, .70)),
    {"method": "union"},
    *({"method": "B", "iou": t, "boost": b} for t, b in product((.50, .65), (0., .01, .02))),
    *({"method": "C", "iou": t, "weight": w} for t, w in product((.55, .65), (1, 2))),
]
SUPPRESSION = (.66, .70)


def preflight(args):
    r1, _ = verify_freeze(args.round1)
    published = read_json(REPO / "results/E7/round1/confirmation.json")
    for name, expected in published["freeze_files_sha256"].items():
        if sha256(args.round1 / name) != expected:
            raise ValueError("Round 1 receipt differs from the formal result")
    e1, ck = load_reference(None, args.archive, args.upper)
    cal, held = split_rows(e1, args.split, args.upper, ck)
    with ZipFile(args.e4_receipts) as bundle:
        raw = bundle.read("evaluation/protocol.json")
    if hashlib.sha256(raw).hexdigest() != E4_PROTOCOL_SHA:
        raise ValueError("E4 protocol digest differs")
    protocol = json.loads(raw)
    expected_e4 = read_json(REPO / "results/external/prediction_distributions.json")[
        "supplemental_common_holdout"]["E4-H"]
    e4_receipt = args.e4 / "predictions_manifest.json"
    e4_predictions = args.e4 / "predictions.jsonl"
    if (not verified_receipt(args.e4, e4_receipt.name, {"evaluation": protocol, "arm": "E4-H"},
                             [e4_predictions.name])
            or sha256(e4_predictions) != expected_e4["predictions_sha256"]):
        raise ValueError("E4-H predictions or manifest differ")
    p = protocol["protocol"]
    if (p["saved_candidate_floor"], p["nms_iou"], p["max_det"], p["rsna_iou_thresholds_strictly_above"],
            p["diagnostic_match_iou_minimum_inclusive"]) != (.001, .70, 300, list(IOU_THRESHOLDS), .50):
        raise ValueError("E4 evaluation settings differ")
    e4 = read_predictions(e4_predictions, [r["patientId"] for r in e1])
    if any((a["gt"], a["group"]) != (b["gt"], b["group"]) for a, b in zip(e1, e4, strict=True)):
        raise ValueError("E1 and E4-H ground truth or groups differ")
    inventory = {}
    for name, rows in (("E1", e1), ("E4-H", e4)):
        boxes = [b for row in rows for b in row["predictions"]]
        if any(len(row["predictions"]) > 300 for row in rows) or any(
                len(b) != 6 or not all(map(math.isfinite, b)) or not .001 <= b[0] <= 1
                or b[1] != 0 or not 0 <= b[2] < b[2] + b[4] <= 1024
                or not 0 <= b[3] < b[3] + b[5] <= 1024 for b in boxes):
            raise ValueError(f"Invalid classes, scores or 1024px XYWH bounds for {name}")
        inventory[name] = {"candidates": len(boxes), "min_score": min(b[0] for b in boxes),
                           "at_or_below_0.10": sum(b[0] <= CONF for b in boxes),
                           "max_per_image": max(len(r["predictions"]) for r in rows)}
    if inventory["E1"]["candidates"] != 96036 or not inventory["E4-H"]["at_or_below_0.10"]:
        raise ValueError("Unexpected candidate completeness")
    s1 = REPO / "results/S1/summary.json"
    s1_raw = s1.read_bytes()
    lf = s1_raw.replace(b"\r\n", b"\n")
    s1_pin = read_json(s1.parent / "manifest.json")["files"][s1.name]["sha256"]
    if s1_pin not in {hashlib.sha256(b).hexdigest() for b in (s1_raw, lf, lf.replace(b"\n", b"\r\n"))}:
        raise ValueError("Formal S1 size definition differs")
    sources = {"e1_archive_sha256": sha256(args.archive), "e1_manifest_sha256": sha256(args.upper),
               "e1_checkpoint_sha256": ck, "e4_h_protocol_sha256": E4_PROTOCOL_SHA,
               "e4_h_manifest_sha256": sha256(e4_receipt), "e4_h_predictions_sha256": sha256(e4_predictions),
               "e4_h_checkpoint_sha256": protocol["checkpoints"]["E4-H"], "e3_split_sha256": sha256(args.split),
               "r1_freeze_sha256": sha256(args.round1 / "freeze.json"), "s1_summary_sha256": s1_pin}
    return cal, held, {r["patientId"]: r["predictions"] for r in e4}, json.loads(s1_raw)[
        "gt_area_tertile_cutoffs_px2"], r1["policy"], inventory, sources


def paired_boxes(a, b, threshold):
    """Greedy cross-model one-to-one pairs by IoU with stable archive-order ties."""
    edges = sorted((-overlap(x[2:], y[2:]), i, j) for i, x in enumerate(a) for j, y in enumerate(b))
    left, right = set(), set()
    for distance, i, j in edges:
        if -distance < threshold:
            break
        if i not in left and j not in right:
            left.add(i)
            right.add(j)
            yield i, j


def transform(a, b, policy, r1):
    method = policy["method"]
    active_a = [x for x in a if x[0] > CONF]
    active_b = [x for x in b if x[0] > CONF]
    if method == "E1":
        return active_a
    if method in ("E4-H", "A", "E7-R1"):
        cfg = r1 if method == "E7-R1" else {**BASELINE, "suppression": policy.get("suppression")}
        return [x for _, x in apply_rule(a if method == "E7-R1" else b, 0, cfg)]
    if method == "D":
        selected = transform(a, b, policy["fusion"], r1)
        return [x for _, x in apply_rule(selected, 0, {**BASELINE, "suppression": policy["suppression"]})]
    if method == "union":
        return active_a + active_b
    if method == "B":
        boost = policy["boost"]
        available_a = [x for x in a if x[0] > CONF - boost]
        available_b = [x for x in b if x[0] > CONF - boost]
        # Match on geometry. At least one member must already be above the
        # operating point, to avoid mutually promoting unsupported low scores.
        matching = tuple(paired_boxes(available_a, available_b, policy["iou"]))
        found_a, found_b = set(), set()
        for i, j in matching:
            if max(available_a[i][0], available_b[j][0]) > CONF:
                found_a.add(i)
                found_b.add(j)
        boosted = [[min(1., x[0] + (boost if i in supported else 0.)), *x[1:]]
                   for pool, supported in ((available_a, found_a), (available_b, found_b))
                   for i, x in enumerate(pool)]
        return [x for x in boosted if x[0] > CONF]
    if method != "C":
        raise ValueError("Unknown fusion policy")
    pairs = tuple(paired_boxes(active_a, active_b, policy["iou"]))
    used_a, used_b = ({i for i, _ in pairs}, {j for _, j in pairs})
    w = policy["weight"]
    fused = []
    for i, j in pairs:
        x, y = active_a[i], active_b[j]
        weight_a, weight_b = w*x[0], y[0]
        fused.append([(w*x[0]+y[0])/(w+1), 0,
                      *((weight_a*u+weight_b*v)/(weight_a+weight_b)
                        for u, v in zip(x[2:], y[2:], strict=True))])
    return fused + [x for i, x in enumerate(active_a) if i not in used_a] + [
        x for i, x in enumerate(active_b) if i not in used_b]


def score_policy(rows, hard, cuts, r1, policy, cohort=False):
    selected, duplicates, ious = [], 0, []
    for row in rows:
        pred = transform(row["predictions"], hard[row["patientId"]], policy, r1)
        hits, _, dup, _ = diagnose(list(enumerate(pred)), row["gt"])
        duplicates += len(dup)
        ious.extend(overlap(pred[index][2:], row["gt"][target]) for target, index in hits.items())
        selected.append({**row, "predictions": pred})
    metrics, matched = evaluate(selected, cuts)
    metrics.update(duplicate_fp=duplicates, background_fp_per_image=metrics["background_fp"] /
                   sum(not r["gt"] for r in rows), f1=2*metrics["tp"] /
                   (2*metrics["tp"]+metrics["fp"]+metrics["fn"]),
                   mean_matched_iou=sum(ious)/len(ious) if ious else None)
    return (metrics, matched, selected) if cohort else metrics


def classify(records):
    baselines = {r["policy"]["method"]: r["metrics"] for r in records[:3]}
    for i, row in enumerate(records):
        method, result = row["policy"]["method"], row["metrics"]
        reference = baselines["E4-H" if method == "A" else "E1"]
        row["reference"] = "E4-H" if method == "A" else "E1"
        row["go"] = i >= 3 and go(result, reference)
        row["research_best_go"] = i >= 3 and go(result, baselines["E7-R1"])
    return baselines


def rank(row):
    m = row["metrics"]
    return (-m["ap"], m["background_fp"], -m["by_size"]["Small"]["tp"], row["index"])


def paired_interval(base, candidate, checkpoint, key, draws=DRAWS):
    import numpy as np

    groups = defaultdict(list)
    for a, b in sorted(zip(base, candidate, strict=True), key=lambda pair: pair[0]["patientId"]):
        if (a["patientId"], a["group"], a["gt"]) != (b["patientId"], b["group"], b["gt"]):
            raise ValueError("Unpaired Holdout bootstrap inputs")
        vals = []
        for row in (a, b):
            preds = [(x[0], x[2:]) for x in row["predictions"] if x[0] > CONF]
            ap = [image_precision(preds, row["gt"], t) for t in IOU_THRESHOLDS]
            vals.append((sum(x for x in ap if x is not None) / len(ap), ap[0] is not None))
        groups[a["group"]].append(vals)
    arrays = [np.asarray(groups[k]) for k in sorted(groups)]
    rng = np.random.default_rng(SEED)
    effects = []
    if checkpoint.exists():
        state = read_json(checkpoint)
        if state["key"] != key or digest(state["data"]) != state["sha256"]:
            raise ValueError("Bootstrap checkpoint differs")
        effects = state["data"]["effects"]
        rng.bit_generator.state = state["data"]["rng"]
    with work_progress("Paired Holdout bootstrap", draws, unit="draw") as advance:
        for _ in effects:
            advance()
        for i in range(len(effects), draws):
            sums = sum(a[rng.integers(len(a), size=len(a))].sum(axis=0) for a in arrays)
            if (sums[:, 1] == 0).any():
                raise ValueError("Bootstrap denominator is zero")
            scores = sums[:, 0]/sums[:, 1]
            effects.append(float(scores[1]-scores[0]))
            if (i+1) % 1000 == 0 or i+1 == draws:
                state = {"rng": rng.bit_generator.state, "effects": effects}
                write_json(checkpoint, {"key": key, "data": state, "sha256": digest(state)})
            advance()
    return {"draws": draws, "seed": SEED, "ci95": np.quantile(effects, [.025, .975]).tolist()}


def run(args):
    start = perf_counter()
    cal, held, hard, cuts, r1, inventory, sources = preflight(args)
    preflight_seconds = perf_counter()-start
    protocol = {
        "run_id": RUN, "sources": sources, "inventory": inventory, "size_cutoffs": cuts,
        "implementation_sha256": {name: sha256(Path(__file__).with_name(name))
                                  for name in ("e7_round2.py", "e7_confirm.py", "e7_round1.py", "rsna_ap.py",
                                               "rsna_reference.py", "run.py", "s2_scaling.py", "e5_holdout.py")},
        "grid": GRID, "fusion_post_suppression": SUPPRESSION, "candidate_floor": .001,
        "policy": "Both arms retain unique boxes; B can promote a below-cutoff box only with an active partner."
                  " C one-to-one WBF uses model weight times confidence for coordinates; mean confidence by model weight."
                  " D refines best feasible B/C only. Model weights fixed at one for B (unscaled confidence).",
        "go": "Positive AP, Recall loss <=0.01, and gain in Small TP, background FP or duplicate FP."
              " A vs E4-H; fusion vs E1; separately compare each to E7-R1.",
        "selection": "Prefer candidates passing the same gate vs E7-R1, then feasible research candidates."
                     " Rank by AP, background FP, Small TP, then declared order (baseline and simpler methods first)."
                     " Union is a control only.",
        "calibration_images": len(cal), "holdout_images": len(held),
        "bootstrap": {"draws": DRAWS, "seed": SEED, "primary": "selected-minus-E7-R1",
                      "design": "one comparison; patient-level paired strata; percentile 95% CI"},
    }
    root = args.output
    root.mkdir(parents=True, exist_ok=True)
    key = digest(protocol)
    saved_or_run(root / "protocol.json", key, lambda: protocol)
    event(f"[Preflight] verified {len(cal)} Calibration / {len(held)} Holdout in {preflight_seconds:.2f}s")

    def search(grid, records):
        with work_progress("Calibration", len(grid), unit="policy") as advance:
            for policy in grid:
                index = len(records)
                def build():
                    t = perf_counter()
                    metrics = score_policy(cal, hard, cuts, r1, policy)
                    return {"index": index, "policy": policy, "metrics": metrics, "seconds": perf_counter()-t}
                row = saved_or_run(root / f"policy-{index:02d}.json", key, build)
                records.append(row)
                advance(method=policy["method"], ap=f"{row['metrics']['ap']:.6f}")
        classify(records)

    records = []
    t = perf_counter()
    search(GRID, records)
    e1_ap, e4_ap, r1_ap = (r["metrics"]["ap"] for r in records[:3])
    expected = (.17666798633105518, .16145778824350254, .1918139134300161)
    if any(not math.isclose(v, ref, rel_tol=0, abs_tol=1e-12) for v, ref in
           zip((e1_ap, e4_ap, r1_ap), expected, strict=True)):
        raise ValueError("Calibration baseline did not reproduce")
    fusions = [r for r in records if r["go"] and r["policy"]["method"] in {"B", "C"}]
    if fusions:
        best = min(fusions, key=rank)["policy"]
        search([{"method": "D", "fusion": best, "suppression": v} for v in SUPPRESSION], records)
    eligible = [r for r in records if r["go"] and r["policy"]["method"] != "union"]
    preferred = [r for r in eligible if r["research_best_go"]]
    chosen = min(preferred or eligible, key=rank, default=None)
    for r in records:
        r["decision"] = ("selected" if r == chosen else "control" if r["index"] < 3 or
                         r["policy"]["method"] == "union" else "lower rank" if r["go"] else "failed gate")
    calibration = saved_or_run(root / "calibration.json", key, lambda: {
        "records": records, "selected": chosen, "seconds": perf_counter()-t})
    freeze = saved_or_run(root / "freeze.json", key, lambda: {
        "run_id": RUN, "partition": "calibration", "policy": chosen["policy"] if chosen else None,
        "protocol_sha256": sha256(root / "protocol.json"), "calibration_sha256": sha256(root / "calibration.json"),
        "primary": "selected-minus-E7-R1"})
    publish_receipt(root, "freeze-manifest.json", [root / n for n in
                    ("protocol.json", "calibration.json", "freeze.json")], {"run_id": RUN})
    if not verified_receipt(root, "freeze-manifest.json") or freeze["policy"] != (
            chosen["policy"] if chosen else None):
        raise ValueError("Freeze verification failed")
    event("[Freeze] " + str(freeze["policy"]))
    result = {"protocol": protocol, "calibration": calibration, "freeze": freeze,
              "freeze_sha256": sha256(root / "freeze.json"), "preflight_seconds": preflight_seconds}
    if chosen:
        t = perf_counter()
        evaluated = {name: score_policy(held, hard, cuts, r1, cfg, cohort=True)
                     for name, cfg in (("E1", GRID[0]), ("E4-H", GRID[1]), ("E7-R1", GRID[2]),
                                       ("selected", freeze["policy"]))}
        expected = (.19198097145036505, .18259420503738685, .20481979405034326)
        if any(not math.isclose(evaluated[name][0]["ap"], ref, rel_tol=0, abs_tol=1e-12)
               for name, ref in zip(("E1", "E4-H", "E7-R1"), expected, strict=True)):
            raise ValueError("Holdout baseline differs")
        base, hits, rows = evaluated["E7-R1"]
        final, matched, selected_rows = evaluated["selected"]
        ci = paired_interval(rows, selected_rows, root / "bootstrap-progress.json", result["freeze_sha256"])
        ci["delta_ap"] = final["ap"] - base["ap"]
        result["holdout"] = {"metrics": {k: v[0] for k, v in evaluated.items()},
                             "transitions_vs": {k: transitions(v[1], matched) for k, v in evaluated.items()
                                                if k != "selected"},
                             "bootstrap": ci, "research_best_go": go(final, base),
                             "seconds": perf_counter()-t}
    result["seconds"] = perf_counter()-start
    write_json(root / "summary.json", result)
    publish_receipt(root, "report-manifest.json", [root / "summary.json", root / "freeze-manifest.json"],
                    {"run_id": RUN})
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for flag in ("archive", "upper", "split", "e4", "e4-receipts", "round1", "output"):
        parser.add_argument("--" + flag, type=Path, required=True)
    run(parser.parse_args())
