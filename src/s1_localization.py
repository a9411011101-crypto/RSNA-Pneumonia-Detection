"""CPU-only E1 localization diagnostics from authenticated archived boxes."""
import argparse
import csv
import io
import json
import math
from collections import Counter, defaultdict
from pathlib import Path
from statistics import fmean
from time import perf_counter
from zipfile import ZipFile

from .analysis import publish_receipt
from .dataset import sha256, write_json
from .leaderboard_audit import load_reference
from .rsna_reference import overlap
from .run import box_assignments

SETTINGS = {"confidence_strictly_above": .10, "saved_candidate_floor": .001, "nms_iou": .70,
            "official_diagnostic_match_iou_minimum_inclusive": .50, "coordinates": "1024px XYWH",
            "area_ratio_small_below": .80, "area_ratio_large_above": 1.25,
            "size_bins": "GT area tertiles, linear interpolation; cut ties remain in lower bin",
            "geometry": "Formal match, best overlapping operating-point box for localization failure, "
                        "or best overlapping saved candidate for below-confidence diagnostics"}
COHORTS = ("matched", "no_saved_candidate", "below_confidence", "localization", "assignment_conflict")
SIZES = ("Small", "Medium", "Large")


def percentile(ordered, q):
    index = (len(ordered)-1)*q
    low, high = math.floor(index), math.ceil(index)
    return ordered[low] + (ordered[high]-ordered[low])*(index-low)


def describe(values):
    ordered = sorted(values)
    if not ordered:
        return {"n": 0}
    return {"n": len(ordered), "mean": fmean(ordered),
            **{name: percentile(ordered, q) for name, q in (
                ("p05", .05), ("p25", .25), ("median", .5), ("p75", .75), ("p95", .95))}}


def dimensions(pred, gt):
    x, y, w, h = pred
    gx, gy, gw, gh = gt
    dx, dy = x+w/2-gx-gw/2, y+h/2-gy-gh/2
    return {"area_ratio": (w*h)/(gw*gh), "width_ratio": w/gw, "height_ratio": h/gh,
            "aspect_ratio_ratio": (w/h)/(gw/gh), "offset_x_px": dx, "offset_y_px": dy,
            "abs_offset_x_px": abs(dx), "abs_offset_y_px": abs(dy),
            "center_distance_px": math.hypot(dx, dy), "offset_x_gt_width": dx/gw,
            "offset_y_gt_height": dy/gh, "center_distance_gt_diagonal": math.hypot(dx, dy)/math.hypot(gw, gh)}


def image_diagnostics(row):
    targets = row["gt"]
    saved = [(b[0], b[2:]) for b in row["predictions"] if b[0] > SETTINGS["saved_candidate_floor"]]
    operating = [(s, b) for s, b in saved if s > SETTINGS["confidence_strictly_above"]]
    minimum = SETTINGS["official_diagnostic_match_iou_minimum_inclusive"]
    assignments = box_assignments(operating, targets, minimum)
    hits = {g: (p, iou) for p, g, iou in assignments if g is not None}
    duplicates = sum(any(overlap(operating[p][1], targets[g]) >= minimum for g in hits)
                     for p, g, _ in assignments if g is None)
    outcomes = []
    for index, gt in enumerate(targets):
        high_iou, _, high_box = max(((overlap(b, gt), -i, b) for i, (_, b) in enumerate(operating)),
                                    default=(0.0, 0, None))
        best_saved, _, saved_box = max(((overlap(b, gt), -i, b) for i, (_, b) in enumerate(saved)),
                                     default=(0.0, 0, None))
        geometry = None
        centered_ceiling = None
        confidence_case = None
        if index in hits:
            group = "matched"
            geometry = dimensions(operating[hits[index][0]][1], gt)
        elif not saved:
            group = "no_saved_candidate"
        elif high_iou >= minimum:
            group = "assignment_conflict"
        elif not operating or best_saved >= minimum:
            group = "below_confidence"
            confidence_case = ("low_score_reaches_iou_half" if best_saved >= minimum
                               else "no_operating_box_and_saved_iou_under_half")
            if best_saved > 0:
                geometry = dimensions(saved_box, gt)
        else:
            group = "localization"
            if high_iou > 0:
                geometry = dimensions(high_box, gt)
                # Upper bound for pure translation of this fixed-size candidate.
                # Width/height and prediction are left intact.
                _, _, w, h = high_box
                _, _, gw, gh = gt
                shared = min(w, gw)*min(h, gh)
                centered_ceiling = shared/(w*h+gw*gh-shared)
        outcomes.append({"area": gt[2]*gt[3], "status": group, "best_operating_iou": high_iou,
                         "best_saved_iou": best_saved, "geometry": geometry,
                         "confidence_case": confidence_case,
                         "centered_same_shape_iou_upper_bound": centered_ceiling})
    tp = len(hits)
    fp = len(operating)-tp
    return outcomes, {"tp": tp, "fp": fp, "fn": len(targets)-tp, "n_gt": len(targets),
                      "n_pred": len(operating), "duplicate_fp": duplicates,
                      "background_fp": fp if not targets else 0}, [iou for _, iou in hits.values()]


def summarize(outcomes):
    grouped = Counter(row["status"] for row in outcomes)
    result = {"gt": len(outcomes), "counts": {k: grouped[k] for k in COHORTS},
              "recall": grouped["matched"]/len(outcomes),
              "localization_fraction_of_gt": grouped["localization"]/len(outcomes),
              "best_operating_iou_all_gt": describe([r["best_operating_iou"] for r in outcomes]),
              "best_saved_iou_all_gt": describe([r["best_saved_iou"] for r in outcomes])}
    result["below_confidence_breakdown"] = dict(Counter(
        r["confidence_case"] for r in outcomes if r["confidence_case"] is not None))
    for population in ("matched", "localization", "below_confidence"):
        geometries = [r["geometry"] for r in outcomes if r["status"] == population and r["geometry"]]
        result[population+"_geometry_n"] = len(geometries)
        if not geometries:
            continue
        result[population+"_geometry"] = {name: describe([g[name] for g in geometries])
                                          for name in geometries[0]}
        ratios = Counter("small" if g["area_ratio"] < SETTINGS["area_ratio_small_below"]
                         else "large" if g["area_ratio"] > SETTINGS["area_ratio_large_above"]
                         else "near" for g in geometries)
        result[population+"_area_bins"] = {key: {"count": ratios[key], "fraction": ratios[key]/len(geometries)}
                                          for key in ("small", "near", "large")}
    ceilings = [r["centered_same_shape_iou_upper_bound"] for r in outcomes
                if r["centered_same_shape_iou_upper_bound"] is not None]
    result["centered_upper_bound"] = {"overlapping_localization_gt": len(ceilings),
                                      "reaches_iou_half": sum(v >= .50 for v in ceilings)}
    return result


def compute(archive, receipt):
    rows, weight = load_reference(None, archive, receipt)
    with ZipFile(archive) as source:
        table = list(csv.DictReader(io.StringIO(source.read("evaluation/per_image.csv").decode())))
        plot = json.loads(source.read("evaluation/plot_data.json"))
    by_id = {r["patientId"]: r for r in table}
    if len(by_id) != len(table) or by_id.keys() != {r["patientId"] for r in rows}:
        raise ValueError("Unexpected per_image inventory")
    for key, value in (("floor", .001), ("nms_iou", .70), ("confidence", .10), ("match_iou", .50),
                       ("max_det", 300), ("coordinate_space", SETTINGS["coordinates"])):
        if plot["settings"][key] != value:
            raise ValueError(f"Unexpected archived setting: {key}")
    outcomes, all_matches = [], []
    totals = Counter()
    background_images = 0
    for row in rows:
        diagnoses, counts, matches = image_diagnostics(row)
        expected = by_id[row["patientId"]]
        if any(counts[k] != int(expected[k]) for k in ("tp", "fp", "fn", "n_gt", "n_pred")):
            raise ValueError("Per-image totals differ from formal run")
        background_images += counts["background_fp"] > 0
        outcomes.extend(diagnoses)
        totals.update(counts)
        all_matches.extend(matches)
    if len(all_matches) != len(plot["matched_ious"]) or any(
            abs(a-b) > 1e-12 for a, b in zip(sorted(all_matches), sorted(plot["matched_ious"]), strict=True)):
        raise ValueError("TP IoU does not match formal plot data")
    areas = sorted(r["area"] for r in outcomes)
    low, high = (percentile(areas, q) for q in (1/3, 2/3))
    groups = defaultdict(list)
    for r in outcomes:
        groups["Small" if r["area"] <= low else "Medium" if r["area"] <= high else "Large"].append(r)
    manifest = json.loads(receipt.read_bytes())
    summary = {"run_id": "e1_yolov8n_30ep_v1", "scope": "S1 exploratory fixed Internal Validation",
               "sources": {"evaluation_manifest_sha256": sha256(receipt), "checkpoint_sha256": weight,
                           **{n+"_sha256": manifest["files"]["evaluation/"+n]["sha256"]
                              for n in ("predictions.jsonl", "predictions_manifest.json",
                                        "per_image.csv", "plot_data.json")}},
               "settings": SETTINGS, "images": len(rows), "total": dict(totals),
               "background_fp_images": background_images,
               "other_positive_fp": totals["fp"]-totals["background_fp"]-totals["duplicate_fp"],
               "gt_area_tertile_cutoffs_px2": [low, high],
               "overall": summarize(outcomes), "by_size": {name: summarize(groups[name]) for name in SIZES}}
    return summary, outcomes


def make_plots(output, summary, outcomes):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    colors = ("#49647c", "#c46647", "#9daab9", "#b69562", "#80728f")
    cohorts = [[r["geometry"] for r in outcomes if r["status"] == name and r["geometry"]]
               for name in ("matched", "localization")]
    labels = [f"Formal TP (n={len(cohorts[0])})", f"Best overlapping miss (n={len(cohorts[1])})"]

    def save(fig, name):
        fig.text(.02, .012, "E1 fixed Internal Validation | conf > 0.10 | NMS 0.70 | match IoU ≥ 0.50",
                 fontsize=8, color="#49647c")
        fig.tight_layout(rect=(0, .045, 1, 1))
        fig.savefig(output / (name+".png"), dpi=180)
        plt.close(fig)

    fig, ax = plt.subplots(figsize=(8, 4.8))
    ax.boxplot([[g["area_ratio"] for g in values] for values in cohorts], whis=(5, 95), showfliers=False)
    ax.set_xticks((1, 2), labels)
    ax.axhspan(.80, 1.25, color=colors[2], alpha=.2, label="Near-size band")
    ax.axhline(1, color=colors[0], linestyle="--")
    ax.set(yscale="log", ylabel="Predicted area / GT area", title="Predicted / GT box area ratio")
    ax.legend()
    save(fig, "area_ratio_distribution")

    fig, ax = plt.subplots(figsize=(8, 4.8))
    for values, label, color in zip(cohorts, labels, colors):
        ordered = sorted(g["center_distance_gt_diagonal"] for g in values)
        ax.step(ordered, [(i+1)/len(ordered) for i in range(len(ordered))], where="post", label=label, color=color)
    ax.set(xlabel="Euclidean center offset / GT diagonal", ylabel="Cumulative fraction",
           title="Normalized center offset distribution")
    ax.legend()
    save(fig, "normalized_center_offset")

    fig, ax = plt.subplots(figsize=(8, 4.8))
    bins = summary["by_size"]
    positions = list(range(3))
    ax.bar([i-.18 for i in positions], [bins[s]["recall"] for s in SIZES], .36, label="Formal recall", color=colors[0])
    ax.bar([i+.18 for i in positions], [bins[s]["localization_fraction_of_gt"] for s in SIZES], .36,
           label="Localization failures / GT", color=colors[1])
    ax.set_xticks(positions, [f"{s} (n={bins[s]['gt']})" for s in SIZES])
    ax.set(ylim=(0, 1), ylabel="Fraction of GT boxes", title="Localization error by GT size")
    ax.legend()
    save(fig, "localization_by_gt_size")

    fig, ax = plt.subplots(figsize=(8, 4.8))
    names = ["Matched", "No saved candidate", "Below confidence", "Localization", "Assignment conflict"]
    counts = [summary["overall"]["counts"][k] for k in COHORTS]
    bars = ax.barh(names, counts, color=colors)
    ax.bar_label(bars, padding=3)
    ax.invert_yaxis()
    ax.set(xlim=(0, max(counts)*1.17), xlabel="GT boxes (n=1,898)", title="Localization failure breakdown")
    save(fig, "localization_failure_breakdown")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("archive", "receipt", "output"):
        parser.add_argument("--"+name, required=True, type=Path)
    args = parser.parse_args()
    start = perf_counter()
    summary, outcomes = compute(args.archive, args.receipt)
    args.output.mkdir(parents=True, exist_ok=False)
    make_plots(args.output, summary, outcomes)
    write_json(args.output / "summary.json", summary)
    publish_receipt(args.output, "manifest.json", sorted(args.output.iterdir()),
                    {"run_id": summary["run_id"], "audit_code_sha256": sha256(Path(__file__)),
                     "sources": summary["sources"]})
    print(f"S1 verified input, aggregated and plotted in {perf_counter()-start:.2f}s")


if __name__ == "__main__":
    main()
