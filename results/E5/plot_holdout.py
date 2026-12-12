"""Draw the E5-D report panels from the checked public aggregates."""
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).parent / "holdout"
COLORS = ["#334155", "#64748b", "#15803d", "#c2410c", "#7e22ce"]


def main():
    result = json.loads((ROOT / "summary.json").read_bytes())
    models = result["models"]
    names = list(models)
    x = np.arange(len(names))
    delta = [models[m]["ap"] - models["D0"]["ap"] for m in names]
    fig, axes = plt.subplots(2, 3, figsize=(13, 8), layout="constrained")
    ax = axes[0, 0]
    ax.bar(names, [models[m]["ap"] for m in names], color=COLORS)
    ax.set(title="Holdout RSNA-style AP", ylabel="RSNA-style AP")
    ax = axes[0, 1]
    for label, key, offset in (("Calibration", "calibration", -.18), ("Holdout", "holdout", .18)):
        d0 = result[key]["D0"]["ap"] if key == "calibration" else models["D0"]["ap"]
        vals = result[key] if key == "calibration" else models
        ax.bar(x+offset, [(vals[m]["ap"]-d0)*100 for m in names], width=.36, label=label)
    ax.axhline(0, color="gray", linewidth=1)
    ax.set(title="AP difference vs D0 by partition", ylabel="Percentage points", xticks=x, xticklabels=names)
    ax.legend(fontsize=8)
    ax = axes[0, 2]
    for m, c in zip(names, COLORS, strict=True):
        ax.scatter(models[m]["recall"], models[m]["precision"], label=m, color=c)
    ax.axvline(result["recall_floor"], linestyle="--", color="gray", label="Recall floor")
    ax.set(title="Precision–Recall", xlabel="Recall", ylabel="Precision")
    ax.legend(fontsize=8)
    ax = axes[1, 0]
    for i, field in enumerate(("tp", "fp", "fn")):
        ax.bar(x+(i-1)*.24, [models[m][field] for m in names], width=.24, label=field.upper())
    ax.set(title="Box-level counts", ylabel="Boxes", xticks=x, xticklabels=names)
    ax.legend(fontsize=8)
    ax = axes[1, 1]
    ax.bar(names, [models[m]["background_fp"] for m in names], color=COLORS)
    ax.set(title="Background false positives", ylabel="FP boxes")
    ax = axes[1, 2]
    for field, offset in (("tp_gain", -.18), ("tp_loss", .18)):
        ax.bar(x+offset, [models[m][field] for m in names], width=.36, label=field.replace("_", " "))
    ax.set(title="GT hit transitions vs D0", ylabel="GT boxes", xticks=x, xticklabels=names)
    ax.legend(fontsize=8)
    fig.suptitle("E5-D · Internal Holdout (2,669 images); D0 and D1 are the same operating point")
    fig.savefig(ROOT / "holdout_comparison.png", dpi=180)
    plt.close(fig)

    fig, axes = plt.subplots(2, 2, figsize=(12, 8), layout="constrained")
    ax = axes[0, 0]
    for i, size in enumerate(("Small", "Medium", "Large")):
        ax.bar(x+(i-1)*.24, [models[m]["by_size"][size]["recall"] for m in names], width=.24, label=size)
    ax.set(title="Recall by fixed S1 GT size", ylabel="Recall", xticks=x, xticklabels=names)
    ax.legend(fontsize=8)
    ax = axes[0, 1]
    for m, c in zip(names, COLORS, strict=True):
        xy = models[m]["ap_by_iou"]
        ax.plot([float(k) for k in xy], list(xy.values()), "o-", label=m, color=c)
    ax.set(title="RSNA-style score by IoU", xlabel="Strict IoU threshold", ylabel="Mean image score")
    ax.legend(fontsize=8)
    ax = axes[1, 0]
    intervals = result["intervals"]
    for y, (name, v) in enumerate(intervals.items()):
        if v["primary"]:
            ax.hlines(y, *[x*100 for x in v["ci97_5"]], color="#a78bfa", linewidth=5, alpha=.6)
        ax.hlines(y, *[x*100 for x in v["ci95"]], color="#334155", linewidth=2)
        ax.scatter(v["delta"]*100, y, color="#334155", zorder=3)
    ax.axvline(0, color="gray", linestyle="--")
    ax.set(yticks=range(len(intervals)), yticklabels=[k.replace("_minus_", " − ") for k in intervals],
           xlabel="AP difference (percentage points)", title="Paired 95% CI · purple 97.5% sensitivity")
    ax = axes[1, 1]
    for name, c, d in zip(names, COLORS, delta, strict=True):
        ax.scatter(models[name]["seconds"], d*100, color=c, label=name)
    ax.axhline(0, color="gray", linestyle="--")
    ax.set(title="Local CPU method cost vs AP difference", xlabel="Seconds (D1 reuses D0)",
           ylabel="Δ AP vs D0 (percentage points)")
    ax.legend(fontsize=8)
    fig.suptitle("E5-D · Internal Holdout diagnostics and paired uncertainty")
    fig.savefig(ROOT / "holdout_diagnostics.png", dpi=180)
    plt.close(fig)


if __name__ == "__main__":
    main()
