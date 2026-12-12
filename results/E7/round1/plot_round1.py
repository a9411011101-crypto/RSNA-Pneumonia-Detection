"""Recreate the Plan B candidate-coverage and confirmation figure."""
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
from matplotlib import pyplot as plt


def main():
    root = Path(__file__).resolve().parent
    s3 = json.loads((root.parents[1] / "S3/summary.json").read_bytes())["diagnostics"]
    report = json.loads((root / "confirmation.json").read_bytes())
    initial = json.loads((root / "calibration.json").read_bytes())
    fig, axes = plt.subplots(2, 2, figsize=(12, 7))
    ax = axes[0, 0]
    coverage = s3["strict_iou_candidate_coverage"]["0.50"]
    names = ["Small", "Medium", "Large"]
    for field, marker, label in (("assigned_saved", "o", "Saved candidates"),
                                 ("assigned_baseline_score", "^", "Score > 0.10")):
        ax.plot(names, [100*coverage[s][field]/coverage[s]["gt"] for s in names],
                marker=marker, label=label)
    ax.set(title="Calibration maximum matching", ylabel="Matched GT (%)", ylim=(0, 105))
    ax.legend(frameon=False, loc="lower right")
    ax = axes[0, 1]
    for rows, label, marker in ((initial["calibration"][1:], "Initial", "x"),
                                (report["selection"]["settings"], "Refinement", "o")):
        ax.scatter([100*r["metrics"]["recall"] for r in rows], [r["metrics"]["ap"] for r in rows],
                   marker=marker, label=label)
    base = report["selection"]["baseline"]
    ax.scatter(100*base["recall"], base["ap"], marker="s", color="#343d4d", label="E1")
    picked = report["selection"]["selected"]["metrics"]
    ax.scatter(100*picked["recall"], picked["ap"], marker="*", s=140, label="Frozen")
    ax.axvline(100*base["recall"]-1, color="#626d79", linestyle="--", label="Recall floor")
    ax.set(title="Calibration trade-off", xlabel="Recall (%)", ylabel="RSNA-style AP")
    ax.legend(fontsize=8, frameon=False)
    ax = axes[1, 0]
    for name, label, color in (("baseline", "E1", "#416587"), ("selected", "Frozen 0.660", "#cb7350")):
        row = report["holdout"][name]
        ax.plot(["Precision", "Recall", "F1", "Small recall"], [100*row[k] for k in
                ("precision", "recall", "f1")] + [100*row["by_size"]["Small"]["recall"]],
                "o-", label=label, color=color)
    ax.set(title="Holdout diagnostics", ylabel="Percent")
    ax.legend(frameon=False)
    ax = axes[1, 1]
    ci = report["holdout"]["bootstrap"]
    lo, hi = ci["percentile_ci_95"]
    point = ci["delta_ap"]
    ax.errorbar(point, 0, xerr=[[point-lo], [hi-point]], fmt="o", capsize=4, color="#cb7350")
    ax.axvline(0, color="#343d4d", linestyle="--")
    ax.set(title="Holdout frozen minus E1 (20,000 paired draws)", xlabel="RSNA-style AP difference",
           yticks=[], xlim=(-.002, .020), ylim=(-1, 1))
    fig.tight_layout(rect=(0, .05, 1, 1))
    fig.text(.025, .02, "Calibration n=2,668. Holdout n=2,669. Fixed weights; no training-seed variation in CI.",
             fontsize=9)
    fig.savefig(root / "round1_evidence.png", dpi=180)


if __name__ == "__main__":
    main()
