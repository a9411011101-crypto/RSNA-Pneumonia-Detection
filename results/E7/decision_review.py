"""Describe Pareto fronts from stored aggregate results only."""

import csv
import json
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BENEFITS = {"ap", "recall", "small_recall", "precision", "f1", "public", "private"}


def csv_rows(path):
    with (ROOT / path).open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def read(path):
    return json.loads((ROOT / path).read_bytes())


def frontier(rows, metrics):
    direction = [1 if metric in BENEFITS else -1 for metric in metrics]
    vectors = [tuple(d * Decimal(str(row[metric])) for d, metric in zip(direction, metrics))
               for row in rows]
    return [not any(all(a >= b for a, b in zip(other, vector))
                    and any(a > b for a, b in zip(other, vector)) for other in vectors)
            for vector in vectors]


def shape(row):
    row = dict(row)
    row["small_recall"] = row.get("small_recall", row.get("Small_recall",
        row.get("by_size", {}).get("Small", {}).get("recall")))
    if row.get("f1") is None and "tp" in row:
        row["f1"] = 2 * row["tp"] / (2 * row["tp"] + row["fp"] + row["fn"])
    return row


def groups():
    e3 = ("recall", "precision", "f1", "background_fp_per_image")
    five = ("ap", *e3)
    seven = ("ap", "recall", "small_recall", "precision", "f1", "background_fp", "duplicate_fp")
    for phase, path in (("confidence", "E3/calibration_sweep.csv"),
                        ("nms", "E3/phase2/calibration_nms.csv")):
        entries = csv_rows(path)
        for model in ("E1", "E2"):
            yield f"E3-{phase}-{model}-Calibration", path, e3, [
                (r["confidence"] if phase == "confidence" else r["nms_iou"], r)
                for r in entries if r["model"] == model
            ]
    for phase, path in (("confidence", "E3/results.json"), ("nms", "E3/phase2/results.json")):
        for model, record in read(path)["held_out"].items():
            yield f"E3-{phase}-{model}-Holdout", path, e3, [
                (k, record[k]) for k in ("baseline", "selected") if record[k] is not None]
    path = "E4/comparison.csv"
    yield "E4-Full-Validation", path, five, [(r["model"], {**r, "ap": r["rsna_ap_primary"]})
                                           for r in csv_rows(path)]
    path = "E5/calibration/calibration_sweep.csv"
    yield "E5-Calibration", path, five, [(f'{r["method"]}-{r["index"]}', r) for r in csv_rows(path)]
    path = "E5/holdout/holdout_summary.csv"
    yield "E5-Holdout", path, seven, [(r["method"], r) for r in csv_rows(path)]
    path = "S2/summary.json"
    data = read(path)
    axes = ("ap", "recall", "small_recall", "precision", "f1", "background_fp")
    yield "S2-Calibration", path, axes, list(data["calibration"].items())
    yield "S2-Holdout", path, axes, [(k, data["holdout"][k]) for k in ("baseline", "selected")]
    path = "E7/round1/calibration.json"
    yield "E7-R1-Initial-Calibration", path, seven, [
        (r["policy"]["name"], r["metrics"]) for r in read(path)["calibration"]]
    path = "E7/round1/confirmation.json"
    data = read(path)
    yield "E7-R1-Refinement-Calibration", path, seven, [
        (r["policy"]["name"], r["metrics"]) for r in data["selection"]["settings"]]
    yield "E7-R1-Holdout", path, seven, [(k, data["holdout"][k]) for k in ("baseline", "selected")]
    path = "E7/round2/calibration.csv"
    yield "E7-R2-Fusion-Calibration", path, seven, [
        (f'{r["method"]}-{r["index"]}', r) for r in csv_rows(path)]
    path = "E7/round2/nms_archive_summary.json"
    yield "E7-R2-SoftNMS-Calibration", path, seven, list(read(path)["comparison"].items())
    path = "E7/round2/soft_nms_last_summary.json"
    data = read(path)
    yield "E7-R2-SoftNMS-Final-Calibration", path, seven, [
        ("E7-R1", data["baseline"]), *((f'{r["threshold"]:.3f}', r) for r in data["results"])]
    path = "external/external_evaluation_summary.csv"
    external = [r for r in csv_rows(path) if r["status"] != "ALIASED_IDENTICAL"]
    r1_holdout_path = "E7/round1/confirmation.json"
    yield "Common-Holdout-AP-only", path + "; " + r1_holdout_path, ("ap",), [
        *((r["experiment"], {"ap": r["common_holdout_ap"]})
          for r in external if r["common_holdout_ap"]),
        ("E7-R1", read(r1_holdout_path)["holdout"]["selected"])]
    r1 = read("E7/round1/external-acceptance.json")["kaggle"]
    for key in ("public", "private"):
        yield f"Kaggle-{key}", path + "; E7/round1/external-acceptance.json", (key,), [
            *((r["experiment"], {key: r[f"{key}_score"]}) for r in external if r[f"{key}_score"]),
            ("E7-R1", {key: r1[f"{key}_score"]})]


def main():
    print("protocol,setting,frontier,source,ap,recall,small_recall,precision,f1,"
          "background_fp,background_fp_per_image,duplicate_fp,public,private")
    import sys
    writer = csv.writer(sys.stdout, lineterminator="\n")
    for protocol, path, metrics, settings in groups():
        names, source_rows = zip(*settings)
        rows = [shape(r) for r in source_rows]
        for name, row, flag in zip(names, rows, frontier(rows, metrics)):
            writer.writerow((protocol, name, int(flag), path, *(
                row[m] if m in metrics else "" for m in ("ap", "recall", "small_recall",
                    "precision", "f1", "background_fp", "background_fp_per_image",
                    "duplicate_fp", "public", "private"))))


if __name__ == "__main__":
    main()
