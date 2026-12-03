"""Private prediction evidence, offline statistics and report figures."""
import csv
import json
import math
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from .dataset import atomic_output, sha256, write_json
from .run import box_assignments
from .progress import event

GROUPS = ("Lung Opacity", "No Lung Opacity / Not Normal", "Normal")
METRICS = ("precision", "recall", "mAP50", "mAP50_95")
SERIES = {
    "train_box_loss": "train/box_loss", "train_cls_loss": "train/cls_loss",
    "train_dfl_loss": "train/dfl_loss", "val_box_loss": "val/box_loss",
    "val_cls_loss": "val/cls_loss", "val_dfl_loss": "val/dfl_loss",
    "precision_by_epoch": "metrics/precision(B)", "recall_by_epoch": "metrics/recall(B)",
    "map50_by_epoch": "metrics/mAP50(B)", "map5095_by_epoch": "metrics/mAP50-95(B)",
}
FIGURES = tuple(SERIES) + (
    "training_summary", "precision_recall_curve", "f1_confidence_curve",
    "precision_confidence_curve", "recall_confidence_curve", "confidence_distribution",
    "iou_distribution", "tp_fp_fn_summary", "fp_per_image_by_group", "false_positive_confidence",
    "false_negative_by_group", "gt_vs_prediction_count", "e0_vs_e1_metrics",
    "e0_vs_e1_training_curves", "e0_vs_e1_fp_per_image", "e0_vs_e1_efficiency",
)
TABLES = ("matches.csv", "per_image.csv", "threshold_sweep.csv", "group_errors.csv",
          "comparison.csv", "plot_data.json", "E1_analysis_summary.md")


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def read_csv(path):
    with Path(path).open(encoding="utf-8-sig", newline="") as stream:
        return [{key.strip(): value for key, value in row.items()}
                for row in csv.DictReader(stream, skipinitialspace=True)]


def save_rows(path, fields, rows):
    with atomic_output(path) as pending, pending.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def file_record(path):
    return {"sha256": sha256(path), "bytes": path.stat().st_size,
            "generated_at": datetime.fromtimestamp(path.stat().st_mtime, timezone.utc).isoformat()}


def publish_receipt(root, name, files, settings):
    write_json(root / name, {"settings": settings, "files": {
        str(Path(file).relative_to(root).as_posix()): file_record(Path(file)) for file in files
    }})


def verified_receipt(root, name, settings=None, required=None):
    try:
        receipt = read_json(root / name)
        files = receipt["files"]
        if not files or (settings is not None and receipt["settings"] != settings):
            return False
        if required is not None and set(files) != set(required):
            return False
        for relative, record in files.items():
            path = root / relative
            if not path.resolve().is_relative_to(root.resolve()):
                return False
            if path.stat().st_size != record["bytes"] or sha256(path) != record["sha256"]:
                return False
        return True
    except (OSError, KeyError, TypeError, ValueError):
        return False


def read_predictions(path, expected):
    with path.open(encoding="utf-8") as stream:
        rows = [json.loads(line) for line in stream]
    if [row["patientId"] for row in rows] != list(expected):
        raise ValueError("Prediction evidence does not match ordered validation IDs")
    for row in rows:
        if row["group"] not in GROUPS:
            raise ValueError("Unexpected validation group")
        for box in row["gt"]:
            if len(box) != 4 or not all(map(math.isfinite, box)) or min(box[2:]) <= 0:
                raise ValueError("Invalid GT box")
        for box in row["predictions"]:
            if (len(box) != 6 or not all(map(math.isfinite, box)) or not 0 <= box[0] <= 1
                    or box[1] != 0 or min(box[4:]) < 0):
                raise ValueError("Invalid prediction box")
    return rows


def prediction_evidence(root, ids, settings, predict_batches=None):
    """Commit each inference batch before assembling the portable JSONL."""
    output = root / "predictions.jsonl"
    if verified_receipt(root, "predictions_manifest.json", settings, ["predictions.jsonl"]):
        return read_predictions(output, ids)
    from tqdm import tqdm

    shards = root / "prediction_batches"
    shards.mkdir(parents=True, exist_ok=True)
    records = []
    inferred = 0
    with tqdm(total=len(ids), desc="Diagnostic Predictions", unit="image", mininterval=1, disable=False) as bar:
        for offset in range(0, len(ids), 16):
            expected = ids[offset:offset + 16]
            name = f"{offset:05d}.jsonl"
            marker = f"{offset:05d}.json"
            if not verified_receipt(shards, marker, settings, [name]):
                if predict_batches is None:
                    raise ValueError("Verified prediction evidence is incomplete; inference is required")
                with atomic_output(shards / name) as pending:
                    rows = predict_batches(expected)
                    pending.write_text("".join(json.dumps(row, allow_nan=False) + "\n" for row in rows),
                                       encoding="utf-8")
                    read_predictions(pending, expected)
                publish_receipt(shards, marker, [shards / name], settings)
                inferred += len(expected)
            records.extend(read_predictions(shards / name, expected))
            bar.update(len(expected))
    event(f"[Diagnostic Predictions] {len(ids):,} images verified | inferred={inferred:,} | reused={len(ids)-inferred:,}")
    with atomic_output(output) as pending:
        pending.write_text("".join(json.dumps(row, allow_nan=False) + "\n" for row in records), encoding="utf-8")
    publish_receipt(root, "predictions_manifest.json", [output], settings)
    return records


def analyze_evidence(rows, confidence, iou, floor):
    from tqdm import tqdm

    matches, per_image = [], []
    total_gt = sum(len(row["gt"]) for row in rows)
    scored = []
    for row in tqdm(rows, desc="Error Analysis", unit="image", mininterval=1, disable=False):
        common = {"patientId": row["patientId"], "group": row["group"]}
        predictions = [(box[0], box[2:]) for box in row["predictions"]]
        assigned = box_assignments(predictions, row["gt"], iou)
        selected_targets = set()
        tp = fp = 0
        for index, gt_index, overlap in assigned:
            score = predictions[index][0]
            matched = gt_index is not None
            scored.append((score, matched))
            selected = score > confidence
            if selected:
                if matched:
                    selected_targets.add(gt_index)
                    tp += 1
                else:
                    fp += 1
            matches.append({**common, "prediction_index": index, "gt_index": gt_index,
                            "confidence": score, "iou": overlap, "outcome": "TP" if matched else "FP",
                            "selected": selected})
        for index in set(range(len(row["gt"]))) - selected_targets:
            matches.append({**common, "prediction_index": None, "gt_index": index,
                            "confidence": None, "iou": None, "outcome": "FN", "selected": True})
        per_image.append({**common, "tp": tp, "fp": fp, "fn": len(row["gt"]) - tp,
                          "n_gt": len(row["gt"]), "n_pred": tp + fp})
    sweep = []
    scored.sort(reverse=True)
    offset = tp = fp = 0
    thresholds = {floor, confidence, *(i / 100 for i in range(101) if i / 100 >= floor)}
    for threshold in sorted(thresholds, reverse=True):
        while offset < len(scored) and scored[offset][0] > threshold:
            matched = scored[offset][1]
            tp += matched
            fp += not matched
            offset += 1
        precision = tp / (tp + fp) if tp + fp else 0.0
        recall = tp / total_gt if total_gt else 0.0
        sweep.append({"confidence": threshold, "tp": tp, "fp": fp, "fn": total_gt - tp,
                      "precision": precision, "recall": recall,
                      "f1": 2 * precision * recall / (precision + recall) if precision + recall else 0.0})
    sweep.reverse()
    groups = []
    for group in GROUPS:
        selected = [row for row in per_image if row["group"] == group]
        counts = {key: sum(row[key] for row in selected) for key in ("tp", "fp", "fn", "n_gt", "n_pred")}
        groups.append({"group": group, "images": len(selected), **counts,
                       "images_with_fp": sum(row["fp"] > 0 for row in selected),
                       "fp_per_image": counts["fp"] / len(selected) if selected else None})
    return matches, per_image, sweep, groups


def checked_history(rows, epochs):
    if [int(row["epoch"]) for row in rows] != list(range(1, epochs + 1)):
        raise ValueError(f"Expected a complete {epochs}-epoch results.csv")
    for row in rows:
        if not all(math.isfinite(float(row[key])) for key in SERIES.values()):
            raise ValueError("Non-finite training metric")
    return rows


def baseline_data(repo, e0_zip=None):
    """Read the verified SSD results table, optionally supplemented by its private export."""
    report = repo / "results/E0/README.md"
    settings_path = repo / "configs/E0.json"
    rerun = read_json(settings_path)["rerun"]
    ssd = report.read_text(encoding="utf-8").split("## E0 Rerun SSD", 1)[1]
    metrics = None
    groups = {}
    for line in ssd.splitlines():
        parts = [item.strip() for item in line.strip().strip("|").split("|")]
        if len(parts) == 6 and all(item.replace(".", "", 1).isdigit() for item in parts[:4]):
            metrics = dict(zip(METRICS, map(float, parts[:4]), strict=True))
        if len(parts) == 7 and parts[0] in GROUPS:
            group, images, tp, fp, fn, images_with_fp, rate = parts
            groups[group] = {"images": int(images), "tp": int(tp), "fp": int(fp), "fn": int(fn),
                             "images_with_fp": int(images_with_fp), "fp_per_image": float(rate)}
    if metrics is None or set(groups) != set(GROUPS):
        raise ValueError("Cannot identify the verified E0 SSD metrics and diagnosis")
    result = {"metrics": metrics, "groups": groups, "diagnosis": rerun["diagnosis"],
              "splits": rerun["split_hashes"], "history": None, "timing": None,
              "source": {"report_sha256": sha256(report), "config_sha256": sha256(settings_path)}}
    if e0_zip:
        import hashlib

        with ZipFile(e0_zip) as archive:
            prefix = rerun["run_id"] + "/"
            def member(name):
                return archive.read(prefix + name)
            handoff = json.loads(member("next_experiment.json"))["baseline_artifacts"]
            history, config = member("results.csv"), member("run_config.json")
            for key, blob in (("history", history), ("run_config", config)):
                if hashlib.sha256(blob).hexdigest() != handoff[key]["sha256"]:
                    raise ValueError(f"E0 ZIP does not match its {key} digest")
            run = json.loads(config)
            if run["run_id"] != rerun["run_id"] or run["split_hashes"] != rerun["split_hashes"]:
                raise ValueError("Wrong E0 comparison run or split")
            with TemporaryDirectory() as temp:
                saved = Path(temp) / "results.csv"
                saved.write_bytes(history)
                result["history"] = checked_history(read_csv(saved), 10)
            result["timing"] = elapsed_from_history(result["history"])
            result["source"]["ssd_results_sha256"] = handoff["history"]["sha256"]
    return result


def elapsed_from_history(history):
    if not all("time" in row for row in history):
        return None
    times = [float(row["time"]) for row in history]
    if (not times or times[0] <= 0 or not all(map(math.isfinite, times))
            or any(b < a for a, b in zip(times, times[1:]))):
        return None
    return times[-1]


def build_tables(root, run, baseline, settings, rows, metrics, epochs):
    history = checked_history(read_csv(run / "results.csv"), epochs)
    confidence, iou, floor = (settings[key] for key in ("confidence", "match_iou", "floor"))
    matches, per_image, sweep, groups = analyze_evidence(rows, confidence, iou, floor)
    for name, table, fields in (
        ("matches.csv", matches, ("patientId", "group", "prediction_index", "gt_index",
                                  "confidence", "iou", "outcome", "selected")),
        ("per_image.csv", per_image, tuple(per_image[0])),
        ("threshold_sweep.csv", sweep, tuple(sweep[0])),
        ("group_errors.csv", groups, tuple(groups[0])),
    ):
        save_rows(root / name, fields, table)
    smoke = settings.get("smoke", False)
    comparable = (not smoke and settings["splits"] == baseline["splits"]
                  and all(settings[key] == value for key, value in baseline["diagnosis"].items()))
    if smoke:
        baseline = {**baseline, "metrics": dict.fromkeys(METRICS), "history": None, "timing": None}
    elif settings["splits"] != baseline["splits"]:
        raise ValueError("Baseline and E1 validation splits differ")
    comparison = [{"metric": key, "E0": baseline["metrics"][key], "E1": metrics[key]} for key in METRICS]
    for group in groups:
        for key in ("tp", "fp", "fn", "fp_per_image"):
            comparison.append({"metric": f"{group}/{key}",
                               "E0": baseline["groups"][group["group"]][key] if comparable else None,
                               "E1": group[key]})
    # Ultralytics' elapsed column is not a reliable total when the process was resumed.
    timing = {"E0": baseline["timing"],
              "E1": (elapsed_from_history(history) if settings.get("single_process") else None)}
    comparison.append({"metric": "training_log_elapsed_seconds", **timing})
    for row in comparison:
        row["delta"] = row["E1"] - row["E0"] if row["E0"] is not None and row["E1"] is not None else None
        row["status"] = "Available" if row["delta"] is not None else "Not Available"
    save_rows(root / "comparison.csv", tuple(comparison[0]), comparison)
    payload = {"history": history, "baseline": baseline, "metrics": metrics, "timing": timing,
               "groups": groups, "compare_errors": comparable, "sweep": sweep, "settings": settings,
               "confidence_values": [m["confidence"] for m in matches if m["confidence"] is not None],
               "matched_ious": [m["iou"] for m in matches if m["selected"] and m["outcome"] == "TP"],
               "fp_confidence": [m["confidence"] for m in matches if m["selected"] and m["outcome"] == "FP"]}
    write_json(root / "plot_data.json", payload)
    peak = max(history, key=lambda row: float(row["metrics/mAP50-95(B)"]))
    delta = None if smoke else metrics["mAP50_95"] - baseline["metrics"]["mAP50_95"]
    best = settings.get("best_epoch") or "Not Available"
    elapsed = settings.get("checkpointed_elapsed_seconds")
    peak_memory = settings.get("gpu_peak_allocated_bytes")
    lines = [
        "# E1 Smoke 診斷（非研究結果）" if smoke else "# E1 分析摘要", "",
        f"- 已核對完整 {epochs} epochs。best.pt 的 epoch 為 {best}，逐 epoch mAP50–95 的最高點則為 epoch {peak['epoch']}。",
        *(f"- YOLO Validation {key} 為 {metrics[key]:.6f}。"
          + ("" if smoke else f"E0 SSD 為 {baseline['metrics'][key]:.6f}。") for key in METRICS),
        ("- 僅驗證流程，所有與 E0 SSD 的直接比較均為 Not Available。" if smoke else
         f"- mAP50–95 差值為 {delta:+.6f}。單次比較{'支持' if delta > 0 else '未支持'}延長訓練改善該指標的假設。"
         "衰減週期一併改變，單次結果無法估計變異。"),
        *(f"- {group['group']} 共 {group['images']} 張，FP {group['fp']}、FN {group['fn']}。"
          for group in groups),
        ("- 正式研究與 E2 規劃應使用完整 E1 驗證結果。" if smoke else
         "- E2 可參考這份驗證基準和分組誤判。比較缺值見 comparison.csv。官方 RSNA Score 未評估。"),
        f"- 累計至完整備份的秒數為 {elapsed if elapsed is not None else 'Not Available'}。"
        f"PyTorch 峰值配置的 VRAM 為 {peak_memory if peak_memory is not None else 'Not Available'} bytes。",
    ]
    with atomic_output(root / "E1_analysis_summary.md") as pending:
        pending.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return payload


def draw_reports(root, payload):
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plots = root / "plots"
    plots.mkdir(parents=True, exist_ok=True)
    settings = payload["settings"]
    fingerprints = {"plot_data_sha256": sha256(root / "plot_data.json"),
                    "style": "E1 reports v2", "dpi": 220}
    smoke = settings.get("smoke", False)
    history, baseline = payload["history"], payload["baseline"]
    sweep, groups = payload["sweep"], payload["groups"]
    names = [item["group"].replace(" / ", "\n/ ") for item in groups]
    blues = ("#24668a", "#d07738", "#4b8269")
    diagnostic = (f"E1 fixed validation | confidence > {settings['confidence']:g} | "
                  f"match IoU {settings['match_iou']:g} | NMS IoU {settings['nms_iou']:g}")
    curves = (f"E1 fixed validation | match IoU {settings['match_iou']:g} | "
              f"NMS IoU {settings['nms_iou']:g} | saved confidence floor {settings['floor']:g}")

    def trace(ax, rows, metric, label=None, color=blues[0]):
        ax.plot([int(row["epoch"]) for row in rows], [float(row[metric]) for row in rows],
                color=color, label=label)
        ax.set(xlabel="Epoch", ylabel=metric)
        ax.grid(alpha=0.25)

    def paired(ax, labels, e0, e1, ylabel):
        positions = range(len(labels))
        for shift, values, label, color in ((-0.18, e0, "E0 SSD", blues[1]),
                                               (0.18, e1, "E1", blues[0])):
            ax.bar([i + shift for i in positions], [v if v is not None else 0 for v in values],
                   width=0.34, color=color, label=label)
            for i, value in enumerate(values):
                if value is None:
                    ax.text(i + shift, 0.02, "Not Available", rotation=90, ha="center",
                            transform=ax.get_xaxis_transform(), fontsize=8)
        ax.set(xticks=list(positions), xticklabels=labels, ylabel=ylabel)
        ax.legend()

    from tqdm import tqdm

    generated = 0
    for name in tqdm(FIGURES, desc="Plot Generation", unit="figure", mininterval=1, disable=False):
        png = plots / f"{name}.png"
        marker = f".{name}.json"
        if verified_receipt(plots, marker, fingerprints, [png.name]):
            continue
        count = 2 if name == "e0_vs_e1_training_curves" else 1
        fig, axes = plt.subplots(2, 2, figsize=(11, 7)) if name == "training_summary" else (
            plt.subplots(1, count, figsize=(7 * count, 4.7)))
        try:
            ax = axes if count == 1 and name != "training_summary" else None
            source = "E1 results.csv"
            if name in SERIES:
                trace(ax, history, SERIES[name])
            elif name == "training_summary":
                for subplot, metric in zip(axes.flat, (SERIES[k] for k in (
                        "train_box_loss", "val_box_loss", "map50_by_epoch", "map5095_by_epoch")), strict=True):
                    trace(subplot, history, metric)
            elif name == "precision_recall_curve":
                ax.plot([row["recall"] for row in sweep], [row["precision"] for row in sweep], color=blues[0])
                ax.set(xlabel="Recall", ylabel="Precision", xlim=(0, 1), ylim=(0, 1))
                source = curves
            elif name.endswith("_confidence_curve"):
                metric = name.split("_")[0]
                ax.plot([row["confidence"] for row in sweep], [row[metric] for row in sweep], color=blues[0])
                ax.set(xlabel="Confidence threshold", ylabel=metric.title(), ylim=(0, 1))
                source = curves
            elif name in ("confidence_distribution", "iou_distribution", "false_positive_confidence"):
                field, label = {
                    "confidence_distribution": ("confidence_values", "Post-NMS confidence"),
                    "iou_distribution": ("matched_ious", "IoU of matched selected TP boxes"),
                    "false_positive_confidence": ("fp_confidence", "Confidence of selected FP boxes"),
                }[name]
                ax.hist(payload[field], bins=20, range=(0, 1), color=blues[0])
                ax.set(xlabel=label, ylabel="Boxes")
                source = curves if field == "confidence_values" else diagnostic
            elif name == "tp_fp_fn_summary":
                for i, field in enumerate(("tp", "fp", "fn")):
                    ax.bar([j + (i-1)*0.24 for j in range(len(names))], [g[field] for g in groups],
                           width=0.23, label=field.upper(), color=blues[i])
                ax.set(xticks=list(range(len(names))), xticklabels=names, ylabel="Boxes")
                ax.legend()
                source = diagnostic
            elif name in ("fp_per_image_by_group", "false_negative_by_group"):
                field = "fp_per_image" if name.startswith("fp_") else "fn"
                ax.bar(names, [g[field] or 0 for g in groups], color=blues)
                ax.set_ylabel("FP boxes per image" if field == "fp_per_image" else "Unmatched GT boxes")
                source = diagnostic
            elif name == "gt_vs_prediction_count":
                positions = range(len(names))
                ax.bar([i-0.18 for i in positions], [g["n_gt"] for g in groups],
                       width=0.34, label="GT", color=blues[1])
                ax.bar([i+0.18 for i in positions], [g["n_pred"] for g in groups],
                       width=0.34, label="Prediction", color=blues[0])
                ax.set(xticks=list(positions), xticklabels=names, ylabel="Boxes")
                ax.legend()
                source = diagnostic
            elif name == "e0_vs_e1_metrics":
                paired(ax, ("Precision", "Recall", "mAP50", "mAP50–95"),
                       [baseline["metrics"][key] for key in METRICS],
                       [payload["metrics"][key] for key in METRICS], "YOLO validation score")
                source = "Verified E0 SSD summary and E1 native YOLO Validation"
            elif name == "e0_vs_e1_training_curves":
                for subplot, key in zip(axes, ("map50_by_epoch", "map5095_by_epoch"), strict=True):
                    if baseline["history"]:
                        trace(subplot, baseline["history"], SERIES[key], "E0 SSD", blues[1])
                    else:
                        subplot.text(.03, .94, "E0: Not Available", transform=subplot.transAxes)
                    trace(subplot, history, SERIES[key], "E1")
                    subplot.legend()
                source = "E0 SSD and E1 results.csv"
            elif name == "e0_vs_e1_fp_per_image":
                comparable = payload["compare_errors"]
                paired(ax, names, [baseline["groups"][g["group"]]["fp_per_image"] if comparable else None
                                   for g in groups], [g["fp_per_image"] for g in groups], "FP boxes per image")
                source = diagnostic
            elif name == "e0_vs_e1_efficiency":
                paired(ax, ["Logged training"], [payload["timing"]["E0"]], [payload["timing"]["E1"]], "Seconds")
                source = "Elapsed results.csv time (single-process runs only); not GPU throughput"
            fig.suptitle(("SMOKE / NOT FOR RESEARCH | " if smoke else "")
                         + name.replace("_", " ").title() + "\n" + source, fontsize=10)
            fig.tight_layout()
            with atomic_output(png) as pending:
                fig.savefig(pending, format="png", dpi=220)
            publish_receipt(plots, marker, [png], fingerprints)
            generated += 1
            print(f"[Plot] {name}.png saved", flush=True)
        finally:
            plt.close(fig)
    event(f"[Plot Generation] {len(FIGURES)} figures verified | generated={generated} | reused={len(FIGURES)-generated}")
    return [plots / f"{name}.png" for name in FIGURES]
