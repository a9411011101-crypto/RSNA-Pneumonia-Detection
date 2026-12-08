"""Redraw the public E5-B aggregate figure without private inputs."""
import csv
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
from matplotlib import pyplot as plt

ROOT = Path(__file__).resolve().parent


def main():
    with (ROOT / "epochs.csv").open(newline="", encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream))
    epochs = [int(row["epoch"]) for row in rows]
    best = max(rows, key=lambda row: float(row["pr_auc"]))
    figure, axes = plt.subplots(2, 3, figsize=(14, 8), layout="constrained")
    for plot, title, fields in (
        (axes[0, 0], "Weighted BCE", (("train_loss", "Train"), ("development_loss", "Development"))),
        (axes[0, 1], "Ranking metrics", (("roc_auc", "ROC-AUC"), ("pr_auc", "Average precision"))),
        (axes[0, 2], "Learning rate at epoch start", (("lr", "LR"),)),
        (axes[1, 0], "At sigmoid score ≥ 0.50", tuple((k, k.title()) for k in ("precision", "recall", "specificity", "f1"))),
        (axes[1, 1], "Brier score (lower is better)", (("brier", "Brier"),)),
    ):
        for key, label in fields:
            plot.plot(epochs, [float(row[key]) for row in rows], "o-", label=label)
        plot.axvline(int(best["epoch"]), color="#64748B", linestyle="--", linewidth=1)
        plot.set(title=title, xlabel="Epoch", xticks=epochs)
        plot.legend(fontsize=8)
    matrix = [[int(best["tn"]), int(best["fp"])], [int(best["fn"]), int(best["tp"])]]
    confusion = axes[1, 2]
    confusion.imshow(matrix, cmap="Blues", alpha=.55)
    for y, line in enumerate(matrix):
        for x, n in enumerate(line):
            confusion.text(x, y, str(n), ha="center", va="center")
    confusion.set(title=f"Best epoch {best['epoch']} · confusion counts", xlabel="Predicted",
                  ylabel="Observed", xticks=[0, 1], yticks=[0, 1])
    figure.suptitle("E5-B ResNet18 | Train-only Development (n=4,270) | best AP at epoch 3, stop at epoch 6")
    figure.savefig(ROOT / "training_summary.png", dpi=180)
    plt.close(figure)


if __name__ == "__main__":
    main()
