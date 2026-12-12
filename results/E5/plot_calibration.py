"""Redraw the public E5-C Calibration figures from the frozen sweep."""
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).parent / "calibration"


def main():
    rows = json.loads((ROOT / "calibration_results.json").read_text())
    freeze = json.loads((ROOT / "freeze_manifest.json").read_text())
    floor = json.loads((ROOT / "search_protocol.json").read_text())["recall_floor"]
    by_method = {name: [r for r in rows if r["method"] == name] for name in freeze["selection"]["arms"]}
    picked = [rows[r["index"]-1] for r in freeze["selection"]["arms"].values() if r]
    colors = dict(zip(by_method, ("#111827", "#2563eb", "#15803d", "#c2410c", "#7e22ce")))
    fig, axes = plt.subplots(2, 2, figsize=(11, 8), layout="constrained")
    ax = axes[0, 0]
    for name, group in by_method.items():
        for feasible in (True, False):
            subset = [r for r in group if r["feasible"] == feasible]
            ax.scatter([r["recall"] for r in subset], [r["ap"] for r in subset], color=colors[name],
                       marker="o" if feasible else "x", alpha=.8, label=name if feasible else None)
    ax.axvline(floor, color="black", linestyle="--", label="Recall floor")
    ax.set(xlabel="Box recall", ylabel="RSNA-style AP", title="All settings · × infeasible")
    ax.legend(fontsize=8, ncol=2)
    ax = axes[0, 1]
    methods = [r["method"] for r in picked]
    palette = [colors[m] for m in methods]
    ax.bar(methods, [r["ap"] for r in picked], color=palette)
    ax.set(ylabel="RSNA-style AP", title="Best feasible setting by arm")
    ax = axes[1, 0]
    for field, label in (("recall", "Recall"), ("precision", "Precision"),
                         ("background_fp_per_image", "Background FP/image")):
        ax.plot(methods, [r[field] for r in picked], "o-", label=label)
    ax.axhline(floor, linestyle="--", color="gray", label="Recall floor")
    ax.set(title="Operating-point diagnostics", ylabel="Fraction or FP/image")
    ax.legend(fontsize=8)
    ax = axes[1, 1]
    ax.bar(list(by_method), [sum(r["seconds"] for r in group) for group in by_method.values()],
           color=list(colors.values()))
    ax.set(title="Setting compute time (D0 and D1 0.10 reuse preflight)", ylabel="Seconds")
    fig.suptitle("E5-C · Calibration only (2,668 images)")
    fig.savefig(ROOT / "calibration_summary.png", dpi=180)
    plt.close(fig)

    fig, axes = plt.subplots(2, 2, figsize=(12, 8), layout="constrained")
    ax = axes[0, 0]
    d1 = by_method["D1"]
    x = [r["parameters"]["t"] for r in d1]
    ax.plot(x, [r["ap"] for r in d1], "o-", label="RSNA-style AP")
    ax.plot(x, [r["recall"] for r in d1], "o-", label="Recall")
    ax.axhline(floor, linestyle="--", color="gray", label="Recall floor")
    ax.set(xlabel="Detector confidence threshold", title="D1 threshold sensitivity")
    ax.legend(fontsize=8)
    for ax, method, xkey in zip(axes.flat[1:], ("F1", "F2", "F3"), ("g", "w", "g"), strict=True):
        group = by_method[method]
        ykeys = ("low", "high") if method == "F3" else ("t",)
        levels = sorted({tuple(r["parameters"][k] for k in ykeys) for r in group})
        columns = sorted({r["parameters"][xkey] for r in group})
        grid = np.empty((len(levels), len(columns)))
        for r in group:
            i = levels.index(tuple(r["parameters"][k] for k in ykeys))
            j = columns.index(r["parameters"][xkey])
            grid[i, j] = r["ap"]
            ax.text(j, i, f"{r['ap']:.3f}" + ("" if r["feasible"] else " ×"),
                    ha="center", va="center", fontsize=8)
        image = ax.imshow(grid, cmap="Blues", alpha=.65, vmin=0, vmax=.20, aspect="auto")
        ax.set(xticks=range(len(columns)), xticklabels=columns, yticks=range(len(levels)),
               yticklabels=[" / ".join(map(str, level)) for level in levels],
               xlabel=xkey, ylabel=" / ".join(ykeys), title=f"{method} RSNA-style AP · × infeasible")
        fig.colorbar(image, ax=ax, fraction=.04)
    fig.suptitle("E5-C · Calibration parameter sensitivity (2,668 images)")
    fig.savefig(ROOT / "parameter_sensitivity.png", dpi=180)
    plt.close(fig)


if __name__ == "__main__":
    main()
