"""From repo root: python results/E2/plot_comparisons.py [--regenerate-paired]."""
import argparse
import csv
import hashlib
import io
import json
from pathlib import Path
from zipfile import ZipFile

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
BLUE, ORANGE, GREEN = "#24668a", "#d07738", "#4b8269"


def read_json(path):
    return json.loads(path.read_bytes())


def digest(data):
    return hashlib.sha256(data).hexdigest()


def verified_rows():
    """Read private per-image tables only after independent receipt verification."""
    paired = []
    for experiment in ("E1", "E2"):
        folder = ROOT / "_inbox" / experiment
        public = read_json(HERE.parent / experiment / "report-manifest.json")
        name = "evaluation_manifest.json"
        receipt, = folder.rglob(name)
        archive, = folder.rglob("evaluation-*.zip")
        assert digest(receipt.read_bytes()) == public["source_receipts_sha256"][name]
        manifest = read_json(receipt)
        assert manifest["settings"]["evaluation"] == public["evaluation_settings"]
        with ZipFile(archive) as bundle:
            for member, record in manifest["files"].items():
                content = bundle.read(member)
                assert (len(content), digest(content)) == (record["bytes"], record["sha256"])
            content = bundle.read("evaluation/per_image.csv")
        rows = list(csv.DictReader(io.StringIO(content.decode())))
        table = {row["patientId"]: row for row in rows}
        assert len(rows) == len(table) == 5337
        paired.append(table)
    return paired


def paired_summary():
    first, second = verified_rows()
    assert first.keys() == second.keys()
    groups = {}
    events = np.zeros((2, 3), dtype=int)
    for key in sorted(first):
        left, right = first[key], second[key]
        group = left["group"]
        gt = int(left["n_gt"])
        assert (group, gt) == (right["group"], int(right["n_gt"]))
        fp1, fp2 = int(left["fp"]), int(right["fp"])
        tp1, tp2 = int(left["tp"]), int(right["tp"])
        groups.setdefault(group, []).append((fp2 - fp1, tp2 - tp1, gt, int(tp2 == 0) - int(tp1 == 0)))
        flags = (tp1 == 0, tp2 == 0) if gt else (fp1 > 0, fp2 > 0)
        if any(flags):
            events[int(gt > 0), ((True, True), (True, False), (False, True)).index(flags)] += 1
    names = ("Lung Opacity", "No Lung Opacity / Not Normal", "Normal")
    strata = [np.array(groups[name]) for name in names]
    assert [len(z) for z in strata] == [1203, 2364, 1770]
    assert strata[0][:, 2].sum() == 1898

    def effects(totals):
        positive, abnormal, normal = totals
        return [(abnormal[0] + normal[0]) / 4134, 100 * positive[1] / positive[2],
                100 * positive[3] / 1203]

    rng = np.random.Generator(np.random.PCG64(42))
    draws = [effects([z[rng.integers(len(z), size=len(z))].sum(axis=0) for z in strata])
             for _ in range(20000)]
    lower, upper = np.quantile(draws, [.025, .975], axis=0)
    point = effects([z.sum(axis=0) for z in strata])
    return {"events": events.tolist(),
            "intervals": np.column_stack([point, lower, upper]).tolist(),
            "bootstrap": {"draws": 20000, "seed": 42, "generator": "PCG64", "group_sizes": dict(zip(names, map(len, strata))),
                          "unit": "paired patient", "interval": "percentile 95%"}}


def save(fig, name, footnote):
    fig.text(.5, .025, footnote, ha="center", fontsize=9)
    fig.tight_layout(rect=(0, .07, 1, .94))
    fig.savefig(HERE / "plots" / f"{name}.png", dpi=220)
    plt.close(fig)


def plot_metrics():
    from src.analysis import baseline_data, METRICS

    reports = [baseline_data(ROOT)["metrics"], read_json(HERE.parent / "E1/metrics.json"), read_json(HERE / "metrics.json")]
    labels = ["E0 SSD · YOLOv8n · 10 epochs", "E1 · YOLOv8n · 30 epochs", "E2 · YOLOv8s · 30 epochs"]
    fig, ax = plt.subplots(figsize=(9, 4.8))
    x = np.arange(len(METRICS))
    for i, (report, label, color) in enumerate(zip(reports, labels, (GREEN, ORANGE, BLUE))):
        values = [report[key] for key in METRICS]
        bars = ax.bar(x + (i-1)*.23, values, width=.22, label=label, color=color)
        ax.bar_label(bars, fmt="%.3f", fontsize=8, padding=2)
    ax.set(xticks=x, xticklabels=["Precision", "Recall", "mAP50", "mAP50–95"], ylim=(0, .57), ylabel="YOLO validation score")
    ax.legend(loc="upper center", ncol=3, fontsize=8, frameon=False)
    fig.suptitle("Fixed-validation detection performance")
    save(fig, "e0_e1_e2_metrics", "Stage 2 fixed validation · 5,337 images · E0 SSD reproduced run · Native YOLO scores")


def plot_paired(summary):
    fig, ax = plt.subplots(figsize=(8, 4.5))
    for i, (label, color) in enumerate(zip(("Both", "E1 only", "E2 only"), (GREEN, ORANGE, BLUE))):
        bars = ax.bar(np.arange(2)+(i-1)*.24, np.array(summary["events"])[:, i], width=.23, label=label, color=color)
        ax.bar_label(bars, padding=3)
    ax.set(xticks=[0, 1], xticklabels=["Background with ≥1 FP\n4,134 images", "Positive with zero TP\n1,203 images"],
           ylabel="Images", ylim=(0, 560))
    ax.legend(frameon=False)
    fig.suptitle("Errors on the same validation images")
    save(fig, "e1_e2_paired_errors", "Confidence > 0.10 · Matching IoU ≥ 0.50 · One-to-one score-ordered matching")

    fig, axes = plt.subplots(1, 3, figsize=(11, 3.5))
    for ax, (value, low, high), label, unit in zip(
        axes, summary["intervals"], ("Background FP/image", "Box recall", "Positive images with zero TP"),
        ("FP boxes per image", "Percentage points", "Percentage points"),
    ):
        ax.axvline(0, ls="--", color=".45")
        ax.errorbar(value, 0, xerr=[[value-low], [high-value]], fmt="o", capsize=6, color=BLUE)
        ax.set(title=label, xlabel=unit, yticks=[], ylim=(-1, 1))
        ax.set_xlim(min(0, low)-.12*(high-low), max(0, high)+.12*(high-low))
    fig.suptitle("E2 − E1 | Paired bootstrap 95% confidence intervals")
    save(fig, "e2_minus_e1_bootstrap",
         "20,000 patient pairs sampled with replacement · seed 42 · stratified by 3 image groups\n"
         "Fixed trained models; variation across training seeds is outside these intervals")


def plot_cost():
    with (HERE / "capacity_comparison.csv").open(newline="", encoding="utf8") as stream:
        rows = {row["metric"]: row for row in csv.DictReader(stream)}
    panels = (("parameters", "Parameters", "Million", 1e6), ("peak_allocated_bytes", "Peak GPU allocation", "GiB", 2**30),
              ("total_training_seconds", "Checkpointed training time", "Hours", 3600),
              ("checkpoint_bytes", "Best checkpoint size", "MB", 1e6))
    fig, axes = plt.subplots(2, 2, figsize=(8, 6))
    for ax, (key, title, unit, scale) in zip(axes.flat, panels):
        for i, (run, color) in enumerate(zip(("E1", "E2"), (ORANGE, BLUE))):
            if raw := rows[key][run]:
                bars = ax.bar(i, float(raw)/scale, width=.52, color=color)
                ax.bar_label(bars, fmt="%.2f", padding=3)
            else:
                ax.text(i, .12, "Not measured", ha="center", transform=ax.get_xaxis_transform())
        ax.set(xticks=[0, 1], xticklabels=["E1", "E2"], xlim=(-.5, 1.5), title=title, ylabel=unit)
        ax.set_ylim(0, ax.get_ylim()[1]*1.2)
    fig.suptitle("Model capacity and run costs")
    save(fig, "e1_e2_model_cost", "Tesla T4 · Training at 512 px, batch 32 · Runtime includes validation and checkpoint backup")


if __name__ == "__main__":
    import sys
    sys.path.insert(0, str(ROOT))
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--regenerate-paired", action="store_true")
    args = parser.parse_args()
    path = HERE / "paired_comparison.json"
    if args.regenerate_paired:
        path.write_bytes((json.dumps(paired_summary(), indent=2) + "\n").encode())
    plot_metrics()
    plot_paired(read_json(path))
    plot_cost()
