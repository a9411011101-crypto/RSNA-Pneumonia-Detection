"""Render report figures from public aggregate CSV and JSON."""
import csv
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt


ROOT = Path(__file__).resolve().parent


def save(fig, title, note, file):
    fig.suptitle(title, fontweight="bold")
    fig.text(.02, .02, note, fontsize=8, color="#34465e")
    fig.tight_layout(rect=(0, .07, 1, .94))
    fig.savefig(ROOT / file, dpi=200, facecolor="white")
    plt.close(fig)


def paired(ax, names, left, right, labels, title):
    x = list(range(len(names)))
    for values, sign, label, color in zip((left, right), (-1, 1), labels,
                                          ("#4878a8", "#bc6b4c"), strict=True):
        ax.bar([i + sign * .19 for i in x], values, .36, label=label, color=color)
    ax.set_xticks(x, names, rotation=28, ha="right")
    ax.set_title(title)
    ax.legend(frameon=False)
    ax.axhline(0, color="#34465e", linewidth=.7)


def main():
    with (ROOT / "external_evaluation_summary.csv").open(newline="", encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream))
    rows = {r["experiment"]: r for r in rows}
    models = ("E0-Historical", "E0-Rerun", "E1", "E2", "E4-R", "E4-H", "E5-F1", "E5-F2", "E5-F3")
    labels = ["E0 Hist.*" if m == "E0-Historical" else "E1*" if m == "E1" else m for m in models]

    def numbers(names, key):
        return [float(rows[m][key]) for m in names]

    fig, axes = plt.subplots(1, 2, figsize=(13, 4.6))
    paired(axes[0], labels, numbers(models, "public_score"), numbers(models, "private_score"),
           ("Public", "Private"), "Kaggle score")
    paired(axes[1], labels, numbers(models, "delta_public_vs_e1"), numbers(models, "delta_private_vs_e1"),
           ("Public delta", "Private delta"), "Absolute score change vs E1")
    save(fig, "Stage 2 late submissions", "3,000 Test images total. * Researcher-reported; other values from screenshots. Aliases omitted.",
         "leaderboard_comparison.png")

    fig, axes = plt.subplots(1, 2, figsize=(13, 4.7))
    common = [m for m in models if rows[m]["common_holdout_ap"]]
    for m in common:
        x, y = numbers([m], "common_holdout_ap")[0], numbers([m], "private_score")[0]
        axes[0].scatter(x, y, color="#4878a8")
        offset = {"E1": (7, -8), "E5-F3": (6, 8), "E5-F1": (-14, -15),
                  "E4-H": (6, -8)}.get(m, (4, 6))
        axes[0].annotate(m, (x, y), xytext=offset, textcoords="offset points", fontsize=8)
    axes[0].margins(x=.12, y=.1)
    axes[0].set(xlabel="Common Holdout RSNA-style AP", ylabel="Kaggle Private score",
                title="Internal vs external (separate samples)")
    fusion = ("E1", "E5-F1", "E5-F2", "E5-F3")
    paired(axes[1], fusion, numbers(fusion, "holdout_precision"), numbers(fusion, "holdout_recall"),
           ("Precision", "Recall"), "Fusion trade-off at frozen policies")
    save(fig, "Fixed internal holdout and external scores",
         "Holdout n=2,669. E4 Holdout from verified-source Colab aggregate; E1 leaderboard score researcher-reported.",
         "internal_external_comparison.png")

    data = json.loads((ROOT / "prediction_distributions.json").read_text(encoding="utf-8"))["models"]
    shown = [m for m in models if "validation" in data.get(m, {})]
    fig, axes = plt.subplots(2, 2, figsize=(13, 8))
    for ax, field, title in zip(axes.flat, ("fraction_with_boxes", "boxes_per_image", "confidence", "area_fraction"),
                                ("Fraction of images with boxes", "Boxes per image", "Median score",
                                 "Median box area / image area"), strict=True):
        def values(part):
            return [v["p50"] if isinstance(v, dict) else v for m in shown for v in [data[m][part][field]]]

        paired(ax, shown, values("validation"), values("hidden_test"), ("Validation", "Hidden Test"), title)
    save(fig, "Prediction distributions at frozen operating points",
         "Validation n=5,337; Hidden Test n=3,000. Native integer XYWH; F2 uses fused score. Test labels unavailable.",
         "prediction_distribution_comparison.png")


if __name__ == "__main__":
    main()
