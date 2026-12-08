"""Independent CPU metric and one-rule sensitivity checks on archived E1 boxes."""
from collections import Counter
from math import fsum, inf, isclose, nextafter

THRESHOLDS = (.40, .45, .50, .55, .60, .65, .70, .75)
TOL = 1e-12
VARIANTS = ("inclusive_threshold", "first_gt", "reverse_confidence_ties", "first_iou_tie",
            "gt_first", "inclusive_pixel_endpoint", "include_double_empty", "micro_average")


def overlap(a, b, inclusive=False):
    extra = int(inclusive)
    a_ends = (a[0] + a[2] + extra, a[1] + a[3] + extra)
    b_ends = (b[0] + b[2] + extra, b[1] + b[3] + extra)
    intersection = 1
    for axis in (0, 1):
        intersection *= max(0, min(a_ends[axis], b_ends[axis]) - max(a[axis], b[axis]))
    area = (a[2] + extra)*(a[3] + extra) + (b[2] + extra)*(b[3] + extra)
    return intersection / (area - intersection) if area > intersection else 0.0


def reference_counts(predictions, targets, threshold, rule="reference"):
    """Baseline assumption: prediction first, highest available IoU, last GT on equal IoU."""
    order = sorted(range(len(predictions)),
                   key=lambda i: (-predictions[i][0], -i if rule == "reverse_confidence_ties" else i))
    matrix = [[overlap(predictions[i][2:], gt, rule == "inclusive_pixel_endpoint")
               for gt in targets] for i in order]

    def eligible(value):
        return value >= threshold if rule == "inclusive_threshold" else value > threshold

    pairs = []
    if rule == "gt_first":
        used = set()
        for j in range(len(targets)):
            for i, row in enumerate(matrix):
                if i not in used and eligible(row[j]):
                    pairs.append((order[i], j))
                    used.add(i)
                    break
    else:
        available = list(range(len(targets)))
        for i, row in enumerate(matrix):
            candidates = [j for j in available if eligible(row[j])]
            if candidates:
                if rule == "first_gt":
                    match = candidates[0]
                else:
                    match = max(candidates, key=lambda j: (row[j], -j if rule == "first_iou_tie" else j))
                pairs.append((order[i], match))
                available.remove(match)
    tp = len(pairs)
    return (tp, len(predictions)-tp, len(targets)-tp), pairs


def evaluation(rows, rule="reference"):
    """Return public aggregate and private comparison rows, using no production metric functions."""
    if rule not in ("reference", *VARIANTS):
        raise ValueError("Unknown audit rule")
    details = []
    seen = set()
    for row in rows:
        patient = row["patientId"]
        if patient in seen:
            raise ValueError("Duplicate image ID")
        seen.add(patient)
        boxes, gt = row["predictions"], row["gt"]
        details.append((patient, bool(boxes or gt),
                        [reference_counts(boxes, gt, t, rule) for t in THRESHOLDS]))
    return aggregate(details, rule), details


def aggregate(details, rule="reference"):
    by_iou = {}
    denominator = sum(active or rule == "include_double_empty" for _, active, _ in details)
    if not denominator:
        raise ValueError("No scored images")
    for i, threshold in enumerate(THRESHOLDS):
        counts = [matches[i][0] for _, _, matches in details]
        totals = [sum(c[j] for c in counts) for j in range(3)]
        if rule == "micro_average":
            ap = totals[0] / sum(totals)
        else:
            ap = fsum(c[0] / sum(c) for c in counts if sum(c)) / denominator
        by_iou[f"{threshold:.2f}"] = dict(ap=ap, tp=totals[0], fp=totals[1], fn=totals[2])
    return {"ap": fsum(v["ap"] for v in by_iou.values()) / len(THRESHOLDS),
            "scored_images": denominator, "by_iou": by_iou}


def differences(left, right):
    image_ids = set()
    counts, assignments = Counter(), Counter()
    private = {}
    for a, b in zip(left, right, strict=True):
        if a[:2] != b[:2]:
            raise ValueError("Comparison image order or eligibility differs")
        for t, x, y in zip(THRESHOLDS, a[2], b[2], strict=True):
            label = f"{t:.2f}"
            if x[0] != y[0]:
                counts[label] += 1
                image_ids.add(a[0])
                private.setdefault(label, []).append(a[0])
            if set(x[1]) != set(y[1]):
                assignments[label] += 1
    return {"changed_score_images": len(image_ids), "changed_counts_by_iou": counts,
            "changed_pairings_by_iou": assignments}, private


def audited_e1(archive, receipt):
    """Production adapters are confined to this comparison entry point."""
    from .dataset import sha256
    from .leaderboard import prediction_string
    from .leaderboard_audit import load_reference, native_boxes
    from .rsna_ap import score
    from .run import box_assignments

    rows, best = load_reference(None, archive, receipt)
    result = {"images": len(rows), "iou_thresholds": THRESHOLDS, "ap_tolerance": TOL,
              "evaluation_manifest_sha256": sha256(receipt), "checkpoint_sha256": best}
    private, reference_traces = {}, {}
    for mode in ("floating", "confidence_roundtrip", "submission"):
        inputs = []
        changed_scores = 0
        for row in rows:
            kept = [p for p in row["predictions"] if p[0] > .10]
            if mode != "floating":
                tokens = prediction_string(native_boxes(kept), (1024, 1024), .10).split()
                serialized = [[float(tokens[i]), 0, *map(float, tokens[i+1:i+5])]
                              for i in range(0, len(tokens), 5)]
                if len(kept) != len(serialized):
                    raise ValueError("Serialization dropped a frozen operating-point box")
                changed_scores += sum(a[0] != b[0] for a, b in zip(kept, serialized, strict=True))
                if mode == "submission":
                    kept = serialized
                else:
                    kept = [[b[0], *original[1:]] for original, b in zip(kept, serialized, strict=True)]
            inputs.append({**row, "predictions": kept})
        reference, details = evaluation(inputs)
        reference_traces[mode] = details
        production = score(inputs, .10)
        prod_details = []
        for row in inputs:
            gt, boxes = row["gt"], row["predictions"]
            diagnostics = []
            for t in THRESHOLDS:
                matches = [(p, g) for p, g, _ in box_assignments([(b[0], b[2:]) for b in boxes],
                                                                gt, nextafter(t, inf)) if g is not None]
                tp = len(matches)
                diagnostics.append(((tp, len(boxes)-tp, len(gt)-tp), matches))
            prod_details.append((row["patientId"], bool(gt or boxes), diagnostics))
        production_totals = aggregate(prod_details)
        if not isclose(production_totals["ap"], production["mean_image_ap"], abs_tol=TOL, rel_tol=0):
            raise ValueError("Production per-image trace disagrees with scorer")
        if production_totals["scored_images"] != production["scored_images"] or any(
                not isclose(v["ap"], production["mean_image_precision_by_iou"][t], abs_tol=TOL, rel_tol=0)
                for t, v in production_totals["by_iou"].items()):
            raise ValueError("Production trace differs at an IoU threshold or in the denominator")
        diff, ids = differences(prod_details, details)
        private[mode] = {"production_vs_reference": ids}
        result[mode] = {"reference": reference, "production": production_totals, "comparison": diff,
                        "confidence_values_changed": changed_scores}
        if mode == "confidence_roundtrip":
            continue
        sensitivities = {}
        for rule in VARIANTS:
            alternative, trace = evaluation(inputs, rule)
            contrast, ids = differences(details, trace)
            sensitivities[rule] = {"ap": alternative["ap"], "delta": alternative["ap"]-reference["ap"],
                                   "scored_images": alternative["scored_images"], **contrast}
            private[mode][rule] = ids
        result[mode]["sensitivities"] = sensitivities
    for label, left, right in (("confidence_only", "floating", "confidence_roundtrip"),
                               ("coordinate_only", "confidence_roundtrip", "submission")):
        summary, ids = differences(reference_traces[left], reference_traces[right])
        result[label] = {**summary, "delta_ap": result[right]["reference"]["ap"]-result[left]["reference"]["ap"]}
        private[label] = ids
    return result, private


if __name__ == "__main__":
    import argparse
    import json
    from pathlib import Path

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", required=True, type=Path)
    parser.add_argument("--receipt", required=True, type=Path)
    args = parser.parse_args()
    aggregate_result, _ = audited_e1(args.archive, args.receipt)
    print(json.dumps(aggregate_result, indent=2, allow_nan=False))
