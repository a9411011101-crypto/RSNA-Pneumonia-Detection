"""Final Calibration-only threshold correction of archived linear Soft-NMS."""

import hashlib
import json
from collections import Counter
from pathlib import Path
from time import perf_counter
from zipfile import ZipFile

from src.e5_holdout import diagnose
from src.e7_round1 import apply_rule, go
from src.rsna_ap import score
from src.rsna_reference import overlap
from src.s1_localization import describe
from src.s2_scaling import SIZES, size_index

HERE = Path(__file__).parent


def sha(payload):
    return hashlib.sha256(payload).hexdigest()


def linear_trace(boxes, entry, minimum, iou_cut):
    active = {i: b[0] for i, b in enumerate(boxes) if b[0] > entry}
    terminal = {}
    ranked = []
    while active:
        i = min(active, key=lambda j: (-active[j], j))
        confidence = active.pop(i)
        terminal[i] = confidence
        ranked.append((i, [confidence, *boxes[i][1:]]))
        for j in list(active):
            iou = overlap(boxes[i][2:], boxes[j][2:])
            if iou > iou_cut:
                active[j] *= 1 - iou
            if active[j] <= minimum:
                terminal[j] = active.pop(j)
    return ranked, terminal


def screen(ranked, threshold):
    return [(i, box) for i, box in ranked if box[0] > threshold]


def metrics(rows, selected, threshold, cuts):
    matched = set()
    duplicates = 0
    background_fp = 0
    gt_sizes = Counter()
    for row, kept in zip(rows, selected, strict=True):
        gt = row["gt"]
        gt_sizes.update(size_index(box, cuts) for box in gt)
        hits, _, repeated, _ = diagnose(kept, gt)
        duplicates += len(repeated)
        background_fp += len(kept) if not gt else 0
        matched.update((row["patientId"], g, size_index(gt[g], cuts)) for g in hits)
    report = score(
        ({**row, "predictions": [b for _, b in kept]} for row, kept in zip(rows, selected, strict=True)),
        threshold,
    )
    tp, boxes, gt_n = len(matched), report["submitted_boxes"], sum(gt_sizes.values())
    hit_sizes = Counter(size for _, _, size in matched)
    return {
        "ap": report["mean_image_ap"], "ap_by_iou": report["mean_image_precision_by_iou"],
        "tp": tp, "fp": boxes-tp, "fn": gt_n-tp, "precision": tp/boxes,
        "recall": tp/gt_n, "f1": 2*tp/(boxes+gt_n), "background_fp": background_fp,
        "duplicate_fp": duplicates,
        "by_size": {name: {"gt": gt_sizes[i], "tp": hit_sizes[i], "recall": hit_sizes[i]/gt_sizes[i]}
                    for i, name in enumerate(SIZES)},
    }, matched


def main():
    start = perf_counter()
    plan_bytes = (HERE / "soft_nms_last_protocol.json").read_bytes()
    plan = json.loads(plan_bytes)
    previous = json.loads((HERE / "nms_archive_summary.json").read_bytes())
    archive = Path("_inbox/E3/E3_E1_NMS_Calibration.zip")
    prefix = "E3/runs/e3_nms_phase2_v1/calibration/E1/nms_0.70/"
    with ZipFile(archive) as z:
        raw = z.read(prefix + "predictions.jsonl")
    if sha(raw) != previous["sources"]["0.7"]["source_sha256"]:
        raise ValueError("Calibration archive member differs from the accepted source")
    rows = [json.loads(line) for line in raw.splitlines()]
    cuts = json.loads((HERE.parent / "round1/calibration.json").read_bytes())["protocol"]["gt_size_cutoffs"]
    entry = plan["entry_confidence_strict_gt"]
    limit = plan["linear_iou_strict_gt"]
    r1 = [apply_rule(row["predictions"], None, {"suppression": .660, "rescue": None}) for row in rows]
    baseline, base_hits = metrics(rows, r1, entry, cuts)
    diag = Counter()
    sizes = Counter()
    old_scores, post_scores = [], []
    original = []
    for row, reference in zip(rows, r1, strict=True):
        boxes, gt = row["predictions"], row["gt"]
        ranked, terminal = linear_trace(boxes, entry, entry, limit)
        original.append(ranked)
        before, *_ = diagnose(reference, gt)
        after, *_ = diagnose(ranked, gt)
        for g in before.keys() - after.keys():
            index = before[g]
            sizes[SIZES[size_index(gt[g], cuts)]] += 1
            old_scores.append(boxes[index][0])
            post_scores.append(terminal[index])
            if any(overlap(b[2:], gt[g]) >= .50 for _, b in ranked):
                diag["retained_candidate_matching_conflict"] += 1
            elif terminal[index] <= entry:
                diag["r1_candidate_pruned_no_retained_alternative"] += 1
            else:
                diag["other"] += 1
    anchor, anchor_hits = metrics(rows, original, entry, cuts)
    for metric in ("ap", "ap_by_iou", "tp", "fp", "fn", "duplicate_fp", "background_fp"):
        if anchor[metric] != previous["comparison"]["0.70-linear"][metric] or (
            baseline[metric] != previous["comparison"]["E7-R1"][metric]
        ):
            raise ValueError(f"Historical parity failed for {metric}")
    lost = len(base_hits-anchor_hits)
    proceed = diag["r1_candidate_pruned_no_retained_alternative"] * 2 > lost
    results = []
    for t in plan["post_decay_thresholds_strict_gt"] if proceed else [entry]:
        started = perf_counter()
        selected = original if t == entry else [
            linear_trace(row["predictions"], entry, t, limit)[0] for row in rows
        ]
        if any(screen(new, entry) != old for new, old in zip(selected, original, strict=True)):
            raise ValueError("Lowered final threshold changed the original ranked prefix")
        report, hits = metrics(rows, selected, t, cuts)
        results.append({"threshold": t, **report, "gained": len(hits-base_hits),
                        "lost": len(base_hits-hits), "go": go(report, baseline),
                        "seconds": perf_counter()-started})
    eligible = [r for r in results if r["go"]]
    best = max((r["ap"] for r in eligible), default=None)
    choice = max((r["threshold"] for r in eligible if best-r["ap"] <= 1e-12), default=None)
    print(json.dumps({
        "run_id": plan["run_id"], "protocol_sha256": sha(plan_bytes), "predictions_sha256": sha(raw),
        "implementation_sha256": sha(Path(__file__).read_bytes()), "baseline": baseline,
        "diagnosis": {"gained": len(anchor_hits-base_hits), "lost": lost, "lost_sizes": sizes,
                      "mechanisms": diag, "r1_scores_original": describe(old_scores),
                      "r1_scores_at_emission_or_pruning": describe(post_scores), "threshold_gate": proceed},
        "results": results, "selected_threshold": choice, "elapsed_seconds": perf_counter()-start,
    }, indent=2))


if __name__ == "__main__":
    main()
