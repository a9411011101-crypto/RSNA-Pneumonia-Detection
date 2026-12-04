"""E3 Phase 2: matched GPU inference with calibration-only NMS selection."""
import argparse
import json
import platform
import shutil
from pathlib import Path
from time import perf_counter

from .analysis import (GROUPS, prediction_evidence, publish_receipt, read_csv, read_json,
                       save_rows, verified_receipt)
from .dataset import LABEL_FILES, atomic_output, inspect_cache, require_ssd, sha256, stage_cache, write_json
from .e1 import cache_paths, layout, predictor, verified_split, verify_evaluation_runtime
from .e3 import BASELINE, NMS, ROOT, RUNS, digest, operation, paired_partitions, select_operation
from .progress import event, run_log, stage

GRID = (.50, .60, .70, .80)
FLOOR = .001
PUBLIC = ("calibration_nms.csv", "selection.json", "results.json", "recall_vs_background_fp.png")


def freeze(path, settings):
    if path.is_file():
        if read_json(path) != settings:
            raise ValueError(f"Frozen settings differ: {path.name}; use a new run directory")
    else:
        write_json(path, settings)


def partition(phase1, split):
    report = ROOT / "results/E3"
    if sha256(phase1) != read_json(report / "manifest.json")["settings"]["private_split_sha256"]:
        raise ValueError("Private split does not match the published Phase 1 receipt")
    rows = [{"patientId": row["patientId"], "group": row["class"]}
            for row in read_csv(split / "val_split.csv")]
    calibration, held = paired_partitions(rows)
    expected = {"calibration": sorted(calibration), "held_out": sorted(held)}
    if read_json(phase1) != expected or (len(calibration), len(held)) != (2668, 2669):
        raise ValueError("Frozen Phase 1 patient partitions differ")
    selection = read_json(report / "selection.json")
    manifest = read_json(report / "manifest.json")
    if sha256(report / "selection.json") != manifest["files"]["selection.json"]["sha256"]:
        raise ValueError("Published Phase 1 selection does not match the receipt")
    return expected, selection["minimum_recall"]


def preflight(project, phase1, work):
    import torch
    import torchvision

    if not work.is_relative_to(Path("/content")) or work.is_relative_to(Path("/content/drive")):
        raise ValueError("Use a Colab SSD path under /content, outside Drive")
    if not torch.cuda.is_available():
        raise RuntimeError("Enable a Colab CUDA GPU runtime")
    raw = project / "stage_2"
    _, split = layout(project)
    e0 = read_json(ROOT / "configs/E0.json")["rerun"]
    verified_split(split, e0, raw)
    ids, minimum = partition(phase1, split)
    archive, sidecar = cache_paths(project)
    _, cache, members = inspect_cache(archive, sidecar, split)
    cache_marker = digest((json.dumps(cache, ensure_ascii=False, indent=2) + "\n").encode())
    weights, sources = {}, {}
    for model, run in RUNS.items():
        report = read_json(ROOT / "results" / model / "report-manifest.json")
        home = project / model / "runs" / run
        config = home / "run_config.json"
        weight = home / "weights/best.pt"
        if report["run_id"] != run or sha256(config) != report["source_receipts_sha256"]["run_config.json"]:
            raise ValueError(f"{model} run configuration is not the verified original")
        provenance = read_json(config)
        expected_weight = (report.get("checkpoint_sha256") or report["local_audit"]["checkpoint_sha256"])["weights/best.pt"]
        if (sha256(weight) != expected_weight or provenance["dataset_provenance"]["cache_manifest.json"] != cache_marker
                or provenance["splits"] != e0["split_hashes"] or provenance["inputs"] != e0["source_csv_hashes"]):
            raise ValueError(f"{model} weight, cache or source provenance differs")
        weights[model] = weight
        sources[model] = {"run_id": run, "best_sha256": expected_weight, "run_config_sha256": sha256(config)}
    verify_evaluation_runtime()
    work.mkdir(parents=True, exist_ok=True)
    if not (work / "dataset").exists():
        require_ssd(work, archive.stat().st_size + sum(members.values()) + 4096*len(members) + 2**30)
    from .e1 import implementation_digest

    settings = {"protocol": "e3_nms_phase2_v1", "nms_grid": list(GRID), "confidence": BASELINE,
                "floor": FLOOR, "matching_iou": .50, "max_det": 300, "image_size": 512, "batch": 16,
                "minimum_recall": minimum, "models": sources, "cache": cache,
                "sidecar_sha256": sha256(sidecar), "stage2_sources": e0["source_csv_hashes"],
                "phase1_split_sha256": sha256(phase1), "reuse_historical_070": False,
                "implementation": implementation_digest(ROOT, ("src/e3.py", "src/e3_nms.py")),
                "runtime": {"python": platform.python_version(), "torch": str(torch.__version__),
                            "torchvision": torchvision.__version__, "cuda": torch.version.cuda,
                            "gpu": torch.cuda.get_device_name(0)}}
    return settings, ids, weights, split, raw, archive, sidecar


def infer(root, phase, model, iou, ids, settings, make_predictor):
    folder = root / phase / model / f"nms_{iou:.2f}"
    config = {"run": settings, "model": model, "phase": phase, "nms_iou": iou,
              "ordered_ids_sha256": digest("\n".join(ids).encode())}
    folder.mkdir(parents=True, exist_ok=True)
    freeze(folder / "config.json", config)
    with stage("Inference and receipts", f"{phase} {model} NMS={iou:g}"):
        started = perf_counter()
        reused = verified_receipt(folder, "predictions_manifest.json", config, ["predictions.jsonl"])
        rows = prediction_evidence(folder, ids, config, None if reused else make_predictor(model, iou))
        elapsed = perf_counter() - started
        event(f"{phase} {model} NMS={iou:g}: {len(rows)} images, invocation {elapsed:.2f}s, merged_reused={reused}")
        if not reused or not (folder / "timing.json").exists():
            write_json(folder / "timing.json", {"images": len(rows), "seconds_this_invocation": elapsed,
                                              "includes_io_and_possible_batch_reuse": True,
                                              "merged_reused": reused})
    return rows, folder


def verify_results(root, settings=None):
    if not verified_receipt(root, "manifest.json", settings, PUBLIC):
        raise ValueError("Incomplete or damaged Phase 2 public results")
    actual = read_json(root / "manifest.json")["settings"]
    if not verified_receipt(root, "private_manifest.json", actual):
        raise ValueError("Incomplete or damaged Phase 2 private results")


def controlled_run(root, ids, settings, get_rows):
    calibration = []
    frozen_path = root / "selection.json"
    for model in RUNS:
        for iou in GRID:
            rows = get_rows("calibration", model, iou, ids["calibration"])
            metrics = operation(rows, BASELINE, floor=FLOOR, nms_iou=iou)
            calibration.append({"model": model, **metrics,
                                "meets_recall": metrics["recall"] >= settings["minimum_recall"]})
    minimum = settings["minimum_recall"]
    choices = {name: select_operation([row for row in calibration if row["model"] == name], minimum)
               for name in RUNS}
    freeze(frozen_path, {"minimum_recall": minimum, "selected": choices})
    choices = read_json(frozen_path)["selected"]
    save_rows(root / "calibration_nms.csv", list(calibration[0]), calibration)
    held = {}
    for model, selected in choices.items():
        selected_iou = selected["nms_iou"] if selected else None
        def evaluate(iou):
            return operation(get_rows("held_out", model, iou, ids["held_out"]), BASELINE,
                             floor=FLOOR, nms_iou=iou)

        baseline = evaluate(NMS)
        candidate = (baseline if selected_iou == NMS else evaluate(selected_iou)) if selected else None
        meets = candidate["recall"] >= minimum if candidate else None
        held[model] = {"baseline": baseline, "baseline_meets_recall": baseline["recall"] >= minimum,
                       "selected": candidate, "selected_meets_recall": meets,
                       "improves_background_fp_within_constraint": bool(
                           meets and candidate["background_fp_per_image"] < baseline["background_fp_per_image"])}
    return calibration, held


def plot(path, calibration, held, choices, minimum):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, axes = plt.subplots(1, 2, figsize=(12, 5), sharex=True, sharey=True)
    for ax, title in zip(axes, ("Calibration (all candidates)", "Held-out (frozen settings)"), strict=True):
        ax.axvline(minimum, ls="--", color=".45", label=f"Minimum recall {minimum:.4f}")
        for model, color in (("E1", "#d07738"), ("E2", "#24668a")):
            points = [r for r in calibration if r["model"] == model]
            chosen = choices[model]
            if ax is axes[1]:
                points = [r for r in (held[model]["baseline"], held[model]["selected"]) if r]
            for row in {r["nms_iou"]: r for r in points}.values():
                iou = row["nms_iou"]
                baseline = iou == NMS
                selected = chosen and iou == chosen["nms_iou"]
                marker = "D" if selected else "s" if baseline else "o"
                ax.scatter(row["recall"], row["background_fp_per_image"], color=color, marker=marker)
                tag = (" baseline" if baseline else "") + (" selected" if selected else "")
                label = f"{model} {iou:.2f}{tag}"
                ax.annotate(label, (row["recall"], row["background_fp_per_image"]),
                            xytext=(5, 5 if model == "E1" else -11), textcoords="offset points", fontsize=7)
        ax.set(title=title, xlabel="Box recall", ylabel="Background FP boxes per image")
        ax.grid(alpha=.2)
        ax.legend(loc="best")
    fig.suptitle("E3 Phase 2 | Fixed confidence > 0.10 · Matching IoU ≥ 0.50")
    fig.tight_layout()
    with atomic_output(path) as pending:
        fig.savefig(pending, dpi=220, format="png")
    plt.close(fig)


def execute(mode, project, private_split, work, run_id):
    if not run_id or Path(run_id).name != run_id or run_id in (".", ".."):
        raise ValueError("Use a simple run ID")
    root = project / "E3/runs" / run_id
    if mode == "verify":
        verify_results(root)
        event("Phase 2 public and private receipts verified")
        return
    settings, ids, weights, split, raw, archive, sidecar = preflight(project, private_split, work)
    event("Preflight passed: verified original settings; all NMS settings will use new inference")
    if mode == "preflight":
        return
    with run_log(root / "logs"):
        freeze(root / "protocol.json", settings)
        smoke_settings = {"protocol": settings, "images": 128}
        if mode == "run" and not verified_receipt(root, "smoke_manifest.json", smoke_settings):
            raise ValueError("Complete the 128-image GPU Smoke first using the same run ID and environment")
        if mode == "run" and (root / "manifest.json").exists():
            verify_results(root, settings)
            event("Completed Phase 2 results verified and reused")
            return
        with stage("SSD dataset staging"):
            yaml = stage_cache(archive, sidecar, split, work / "dataset")

        def factory(model, iou):
            return predictor(weights[model], yaml, split / "val_split.csv", raw / LABEL_FILES[0],
                             {"floor": FLOOR, "nms_iou": iou, "max_det": 300})

        # Check each new payload against the canonical group and all GT coordinates.
        expected = {row["patientId"]: (row["class"], []) for row in read_csv(split / "val_split.csv")}
        for row in read_csv(raw / LABEL_FILES[0]):
            key = row["patientId"]
            if row["Target"] == "1" and key in expected:
                expected[key][1].append([float(row[k]) for k in ("x", "y", "width", "height")])
        private = []
        timings = []

        def get_rows(phase, model, iou, selected_ids):
            rows, folder = infer(root, phase, model, iou, selected_ids, settings, factory)
            if any((row["group"], row["gt"]) != expected[row["patientId"]] for row in rows):
                raise ValueError("Prediction group or GT differs from the fixed source")
            private.extend(folder / name for name in ("predictions.jsonl", "predictions_manifest.json", "timing.json"))
            timings.append({"phase": phase, "model": model, "nms_iou": iou,
                            **read_json(folder / "timing.json")})
            return rows

        if mode == "smoke":
            # Include all classes and keep every smoke image within calibration.
            quotas = (44, 42, 42)
            smoke_ids = sorted(key for group, count in zip(GROUPS, quotas, strict=True)
                               for key in [k for k in ids["calibration"] if expected[k][0] == group][:count])
            if len(smoke_ids) != 128:
                raise ValueError("Smoke sample must contain 128 calibration images")
            for model in RUNS:
                for iou in GRID:
                    rows = get_rows("smoke", model, iou, smoke_ids)
                    operation(rows, BASELINE, floor=FLOOR, nms_iou=iou)
            publish_receipt(root, "smoke_manifest.json", private, smoke_settings)
            if not verified_receipt(root, "smoke_manifest.json", smoke_settings):
                raise ValueError("GPU Smoke receipt mismatch")
            event("GPU Smoke verified: 128 unique calibration images per model/NMS")
            return
        calibration, held = controlled_run(root, ids, settings, get_rows)
        selection = read_json(root / "selection.json")
        write_json(root / "results.json", {"selection": selection, "held_out": held, "inference_timing": timings})
        plot(root / PUBLIC[-1], calibration, held, selection["selected"], settings["minimum_recall"])
        publish_receipt(root, "private_manifest.json", private, settings)
        publish_receipt(root, "manifest.json", [root / name for name in PUBLIC], settings)
        verify_results(root, settings)
        event("Phase 2 public and private receipts verified")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("preflight", "smoke", "run", "verify"))
    parser.add_argument("--project", type=Path, required=True)
    parser.add_argument("--phase1-split", type=Path, required=True)
    parser.add_argument("--work", type=Path, default=Path("/content/rsna_e3_phase2"))
    parser.add_argument("--run-id", default="e3_nms_phase2_v1")
    args = parser.parse_args()
    execute(args.mode, args.project.resolve(), args.phase1_split, args.work.resolve(), args.run_id)
