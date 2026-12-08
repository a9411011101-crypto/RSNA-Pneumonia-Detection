"""CPU-only S2 fixed-grid scaling on already archived post-NMS E1 boxes."""
import argparse
import math
from pathlib import Path
from time import perf_counter

from .analysis import publish_receipt, read_json, verified_receipt
from .dataset import sha256, write_json
from .e1 import REPO
from .e3 import paired_partitions
from .leaderboard_audit import load_reference
from .rsna_ap import score
from .run import box_assignments

FACTORS = (1.00, .96, .90, .875, .81)
CONFIDENCE = .10
MATCH_IOU = .50
TIE_TOLERANCE = 1e-12
SIZES = ("Small", "Medium", "Large")
S1 = REPO / "results/S1"
E3_RECEIPT = REPO / "results/E3/manifest.json"


def scale_box(box, factor):
    x, y, w, h = box
    if factor not in FACTORS or not all(map(math.isfinite, box)) or not (
            0 <= x < x+w <= 1024 and 0 <= y < y+h <= 1024):
        raise ValueError("Invalid factor or inconsistent native box bounds")
    if factor == 1:
        return list(box)
    result = [x+w*(1-factor)/2, y+h*(1-factor)/2, w*factor, h*factor]
    x, y, w, h = result
    if not (0 <= x < x+w <= 1024 and 0 <= y < y+h <= 1024):
        raise ValueError("Scaled box outside native image")
    return result


def scale_rows(rows, factor):
    return [{**r, "predictions": [[b[0], b[1], *scale_box(b[2:], factor)] for b in r["predictions"]]}
            for r in rows]


def split_rows(rows, private_split, upper, checkpoint):
    settings = read_json(E3_RECEIPT)["settings"]
    e1 = settings["sources"]["E1"]
    upper_json = read_json(upper)
    if (sha256(private_split) != settings["private_split_sha256"]
            or sha256(upper) != e1["evaluation_manifest_sha256"]
            or checkpoint != e1["best_sha256"]
            or upper_json["files"]["evaluation/predictions.jsonl"]["sha256"] != e1["predictions_sha256"]
            or upper_json["settings"]["evaluation"]["splits"] != e1["splits"]):
        raise ValueError("E1 or private E3 split differs from formal receipt")
    calibration, holdout = paired_partitions(rows)
    expected = {"calibration": sorted(calibration), "held_out": sorted(holdout)}
    if (read_json(private_split) != expected or (len(calibration), len(holdout)) != (2668, 2669)
            or calibration & holdout or calibration | holdout != {r["patientId"] for r in rows}):
        raise ValueError("Frozen E3 partitions do not match the E1 inventory")
    return [r for r in rows if r["patientId"] in calibration], [r for r in rows if r["patientId"] in holdout]


def size_index(box, cuts):
    area = box[2]*box[3]
    return 0 if area <= cuts[0] else 1 if area <= cuts[1] else 2


def evaluate(rows, cuts):
    rsna = score(rows, CONFIDENCE)
    matched = set()
    total_gt = [0, 0, 0]
    hits = [0, 0, 0]
    background_fp = 0
    for row in rows:
        gt = row["gt"]
        preds = [(p[0], p[2:]) for p in row["predictions"] if p[0] > CONFIDENCE]
        if not gt:
            background_fp += len(preds)
        sizes = [size_index(g, cuts) for g in gt]
        for size in sizes:
            total_gt[size] += 1
        for _, target, _ in box_assignments(preds, gt, MATCH_IOU):
            if target is not None:
                matched.add((row["patientId"], target, sizes[target]))
                hits[sizes[target]] += 1
    tp = len(matched)
    fp, fn = rsna["submitted_boxes"]-tp, sum(total_gt)-tp
    return {"ap": rsna["mean_image_ap"], "ap_by_iou": rsna["mean_image_precision_by_iou"],
            "precision": tp/(tp+fp) if tp+fp else 0.0, "recall": tp/(tp+fn),
            "tp": tp, "fp": fp, "fn": fn, "boxes": rsna["submitted_boxes"], "background_fp": background_fp,
            "scored_images": rsna["scored_images"], "by_size": {
                name: {"gt": n, "tp": m, "recall": m/n if n else None}
                for name, n, m in zip(SIZES, total_gt, hits, strict=True)}}, matched


def choose(calibration):
    baseline = calibration[1.0]["ap"]
    best = max(v["ap"] for v in calibration.values())
    if best <= baseline + TIE_TOLERANCE:
        return 1.0
    return max(k for k, v in calibration.items() if best-v["ap"] <= TIE_TOLERANCE)


def transitions(baseline, selected):
    lost, gained = baseline - selected, selected - baseline
    return {"lost_tp": len(lost), "new_tp": len(gained),
            "by_size": {name: {"lost_tp": sum(k[2] == i for k in lost),
                               "new_tp": sum(k[2] == i for k in gained)} for i, name in enumerate(SIZES)}}


def run(archive, upper, private_split, output):
    start = perf_counter()
    rows, checkpoint = load_reference(None, archive, upper)
    calibration, holdout = split_rows(rows, private_split, upper, checkpoint)
    if not verified_receipt(S1, "manifest.json", required=["area_ratio_distribution.png",
            "localization_by_gt_size.png", "localization_failure_breakdown.png", "normalized_center_offset.png",
            "summary.json"]):
        raise ValueError("S1 size bin provenance failed")
    s1 = read_json(S1 / "summary.json")
    if s1["sources"]["evaluation_manifest_sha256"] != sha256(upper):
        raise ValueError("S1 size bins come from another reference")
    cuts = s1["gt_area_tertile_cutoffs_px2"]
    calibration_results = {f: evaluate(scale_rows(calibration, f), cuts)[0] for f in FACTORS}
    selected = choose(calibration_results)
    output.mkdir(parents=True, exist_ok=False)
    selection = {"factor": selected, "source": "calibration only", "factors": FACTORS,
                 "tie_tolerance": TIE_TOLERANCE, "tie_rule": "closest to identity",
                 "calibration_ap": {str(f): result["ap"] for f, result in calibration_results.items()}}
    write_json(output / "selection.json", selection)
    # Holdout is evaluated only after persisting selection and never for other factors.
    baseline, base_matches = evaluate(scale_rows(holdout, 1.0), cuts)
    final, selected_matches = (baseline, base_matches) if selected == 1.0 else evaluate(
        scale_rows(holdout, selected), cuts)
    summary = {"run_id": "e1_yolov8n_30ep_v1_s2", "selection": selection,
               "settings": {"saved_floor": .001, "confidence_strictly_above": CONFIDENCE,
                            "original_nms_iou": .70, "max_det": 300, "rerun_nms": False,
                            "coordinate_space": "1024px floating XYWH", "match_iou_inclusive": MATCH_IOU,
                            "calibration_images": len(calibration), "holdout_images": len(holdout),
                            "gt_area_cutoffs_px2": cuts},
               "sources": {"evaluation_manifest_sha256": sha256(upper), "checkpoint_sha256": checkpoint,
                           "e3_receipt_sha256": sha256(E3_RECEIPT), "private_split_sha256": sha256(private_split),
                           "s1_summary_sha256": sha256(S1 / "summary.json")},
               "calibration": calibration_results, "holdout": {"baseline": baseline, "selected": final,
                   "delta_ap": final["ap"]-baseline["ap"], "delta_recall": final["recall"]-baseline["recall"],
                   "transitions": transitions(base_matches, selected_matches)}}
    plots(output, summary)
    write_json(output / "summary.json", summary)
    publish_receipt(output, "manifest.json", sorted(output.iterdir()),
                    {"run_id": summary["run_id"], "sources": summary["sources"],
                     "audit_code_sha256": sha256(Path(__file__))})
    return summary, perf_counter()-start


def plots(output, summary):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    blue, orange = "#49647c", "#c46647"
    chosen = summary["selection"]["factor"]
    held = summary["holdout"]

    def save(fig, name, partition):
        fig.text(.02, .015, f"E1 | {partition} | conf > 0.10 | original post-NMS candidates",
                 fontsize=8, color=blue)
        fig.tight_layout(rect=(0, .045, 1, 1))
        fig.savefig(output / f"{name}.png", dpi=180)
        plt.close(fig)

    fig, ax = plt.subplots(figsize=(8, 4.8))
    ordered = sorted(FACTORS)
    ax.plot(ordered, [summary["calibration"][f]["ap"] for f in ordered], "o-", color=blue)
    ax.scatter([chosen], [summary["calibration"][chosen]["ap"]], color=orange, label="Frozen choice", zorder=5)
    ax.axhline(summary["calibration"][1.0]["ap"], color="#9daab9", linestyle="--", label="Identity AP")
    ax.set(xlabel="Center-preserving scaling factor", ylabel="RSNA-style AP",
           title="Calibration AP vs scaling factor")
    ax.set_xticks(ordered, [str(f) for f in ordered])
    ax.legend()
    save(fig, "calibration_ap_by_factor", "Calibration n=2,668")

    fig, axes = plt.subplots(1, 2, figsize=(8, 4.8))
    for ax, metric, title in zip(axes, ("ap", "recall"), ("RSNA-style AP", "Recall at IoU ≥ 0.50"), strict=True):
        values = [held["baseline"][metric], held["selected"][metric]]
        bars = ax.bar(["Identity", f"Selected {chosen:g}"], values, color=[blue, orange])
        ax.bar_label(bars, fmt="%.5f")
        ax.set(title=title, ylim=(0, max(values)*1.2))
    fig.suptitle("Holdout baseline vs frozen scaling")
    save(fig, "holdout_baseline_vs_selected", "Internal Holdout n=2,669")

    fig, ax = plt.subplots(figsize=(8, 4.8))
    delta = [100*(held["selected"]["by_size"][s]["recall"]-held["baseline"]["by_size"][s]["recall"])
             for s in SIZES]
    bars = ax.bar([f"{s} (n={held['baseline']['by_size'][s]['gt']})" for s in SIZES],
                  delta, color=[blue if v >= 0 else orange for v in delta])
    ax.axhline(0, color="#555555", linewidth=1)
    ax.bar_label(bars, fmt="%+.2f", padding=4)
    ax.set(ylabel="Recall change (percentage points)", title="Holdout recall change by GT size")
    ax.margins(y=.2)
    save(fig, "recall_change_by_gt_size", "Internal Holdout n=2,669")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("archive", "receipt", "private-split", "output"):
        parser.add_argument("--"+name, required=True, type=Path)
    args = parser.parse_args()
    _, elapsed = run(args.archive, args.receipt, args.private_split, args.output)
    print(f"S2 input verification, fixed-grid experiment and figures completed in {elapsed:.2f}s")
