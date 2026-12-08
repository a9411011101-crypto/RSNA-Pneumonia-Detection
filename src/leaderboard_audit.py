"""Read-only E1 audit. Replays fixed Validation only; never submits or trains."""
import argparse
import hashlib
import io
import json
import math
import platform
import sys
from collections import Counter
from contextlib import contextmanager
from importlib.metadata import version
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event, Thread
from time import perf_counter
from zipfile import ZipFile

from .analysis import publish_receipt, read_csv, read_json, read_predictions, verified_receipt
from .dataset import copy_progress, inspect_cache, require_ssd, sha256, write_json
from .e1 import REPO, cache_paths, layout, predictor, verified_split, verify_evaluation_runtime
from .e2 import check_e1_cache
from .e3 import checked_payload, operation
from .leaderboard import (BASE_CONFIDENCE, CANDIDATE_FLOOR, IMAGE_SIZE, MAX_DET,
                          checkpoint_source, dicom_dimensions, prediction_string, prepare_image)
from .rsna_ap import score

NMS = .70
BATCH = 16
SUBMISSION_SHA = "3219ed74abf611d05dc69267ce5d18dfef58c2982920b9675ad066bea7173e57"
REPORT = REPO / "results/E1/report-manifest.json"
PAIRS = ("archive_vs_png", "archive_vs_dicom", "png_vs_dicom")
LEVELS = ("candidate_floor", "strict_operating_point")
KINDS = ("ordered_exact", "exact_boxes_reordered", "ordered_within_tolerance",
         "box_count_changed", "box_values_changed")
POLICY = {"image_size": IMAGE_SIZE, "batch": BATCH, "candidate_floor": CANDIDATE_FLOOR,
          "confidence_strictly_above": BASE_CONFIDENCE, "nms_iou": NMS, "max_det": MAX_DET}


def audit_log(message):
    print(message, file=sys.stderr, flush=True)


@contextmanager
def audit_stage(name, *, announce=True, heartbeat_seconds=30):
    started = perf_counter()
    done = Event()

    def pulse():
        while not done.wait(heartbeat_seconds):
            audit_log(f"[{name}] RUNNING {perf_counter() - started:.1f}s")

    if announce:
        audit_log(f"[{name}] START")
    heartbeat = Thread(target=pulse, daemon=True)
    heartbeat.start()
    try:
        yield
    except BaseException as error:
        audit_log(f"[{name}] FAILED after {perf_counter() - started:.1f}s ({type(error).__name__})")
        raise
    finally:
        done.set()
        heartbeat.join()
    if announce:
        audit_log(f"[{name}] OK in {perf_counter() - started:.1f}s")


def gpu_check():
    import torch

    available = torch.cuda.is_available()
    audit_log(f"[GPU] CUDA available={available} | PyTorch CUDA={torch.version.cuda}")
    if not available:
        raise RuntimeError("Replay requires CUDA device 0. Enable a GPU runtime (T4 recommended).")
    audit_log(f"[GPU] device=0 | {torch.cuda.get_device_name(0)} | batch={BATCH}")


def load_reference(project, archive, receipt):
    report = read_json(REPORT)
    if archive is not None:
        rows, settings, best = checked_payload(archive, receipt, REPORT)
    else:
        root, _ = layout(project)
        receipt = root / "evaluation_manifest.json"
        if (sha256(receipt) != report["source_receipts_sha256"]["evaluation_manifest.json"]
                or not verified_receipt(root, receipt.name)):
            raise ValueError("Formal E1 Evaluation Manifest or its members failed verification")
        settings = read_json(receipt)["settings"]["evaluation"]
        best = report["local_audit"]["checkpoint_sha256"]["weights/best.pt"]
        if not verified_receipt(root / "evaluation", "predictions_manifest.json",
                                {**settings, "best_sha256": best}, ["predictions.jsonl"]):
            raise ValueError("Formal prediction receipt differs from E1 evaluation settings")
        _, split = layout(project)
        ids = [r["patientId"] for r in read_csv(split / "val_split.csv")]
        rows = read_predictions(root / "evaluation/predictions.jsonl", ids)
    if (settings != report["evaluation_settings"] or settings["floor"] != CANDIDATE_FLOOR
            or settings["max_det"] != MAX_DET or settings["nms_iou"] != NMS
            or len(rows) != 5337 or len({r["patientId"] for r in rows}) != 5337
            or sum(len(r["gt"]) for r in rows) != 1898):
        raise ValueError("Expected the frozen E1 diagnostics and full Validation inventory")
    return rows, best


def native_boxes(boxes):
    return [(p[0], (p[2]/2, p[3]/2, (p[2]+p[4])/2, (p[3]+p[5])/2)) for p in boxes]


def rounding_effect(rows):
    serialized = []
    changes = boxes = 0
    for row in rows:
        values = prediction_string(native_boxes(row["predictions"]), (1024, 1024), BASE_CONFIDENCE).split()
        output = [[float(values[i]), 0, *map(float, values[i+1:i+5])] for i in range(0, len(values), 5)]
        kept = [p for p in row["predictions"] if p[0] > BASE_CONFIDENCE]
        changes += sum(a != b for a, b in zip(kept, output, strict=True))
        boxes += len(output)
        serialized.append({**row, "predictions": output})
    return {"boxes": boxes, "boxes_with_changed_coordinates": changes,
            "rsna_style": {"floating": score(rows, BASE_CONFIDENCE),
                           "submission_coordinates": score(serialized, BASE_CONFIDENCE)},
            "diagnostics": {"floating": operation(rows, BASE_CONFIDENCE, floor=CANDIDATE_FLOOR, nms_iou=NMS),
                            "submission_coordinates": operation(serialized, BASE_CONFIDENCE,
                                                                floor=CANDIDATE_FLOOR, nms_iou=NMS)}}


def compare(expected, actual):
    """Compare ordered post-NMS scores/classes/XYWH, without silently matching near misses."""
    if len(expected) != len(actual):
        return "box_count_changed"
    if sorted(expected) == sorted(actual):
        return "ordered_exact" if expected == actual else "exact_boxes_reordered"
    if all(a[1] == b[1] and math.isclose(a[0], b[0], rel_tol=0, abs_tol=1e-5)
           and all(math.isclose(x, y, rel_tol=0, abs_tol=.01) for x, y in zip(a[2:], b[2:], strict=True))
           for a, b in zip(expected, actual, strict=True)):
        return "ordered_within_tolerance"
    return "box_values_changed"


def submission_receipt(folder, best):
    if not verified_receipt(folder, "manifest.json", required=["submission.csv"]):
        raise ValueError("Submitted CSV or private receipt failed integrity validation")
    receipt = read_json(folder / "manifest.json")["settings"]
    expected = {"run_id": "e1_yolov8n_30ep_v1", "model": "E1", "status": "CSV_VALIDATED",
                "checkpoint_sha256": best, "confidence_strictly_above": BASE_CONFIDENCE,
                "nms_iou": NMS, "nms_candidate_floor": CANDIDATE_FLOOR,
                "max_det": MAX_DET, "image_size": IMAGE_SIZE, "batch": BATCH}
    if (any(receipt.get(k) != v for k, v in expected.items())
            or sha256(folder / "submission.csv") != SUBMISSION_SHA
            or receipt.get("validation", {}).get("submission_csv_sha256") != SUBMISSION_SHA):
        raise ValueError("Private receipt differs from the submitted hash or frozen E1 settings")
    expected_code = receipt["source_sha256"].get("src/leaderboard.py")
    content = (REPO / "src/leaderboard.py").read_bytes()
    if expected_code not in {hashlib.sha256(content).hexdigest(),
                             hashlib.sha256(content.replace(b"\r\n", b"\n")).hexdigest()}:
        raise ValueError("Replay requires the exact submission source")
    return {"csv_sha256": SUBMISSION_SHA, "submitted_runtime": receipt["runtime"]}


def classify(result):
    replayed = result["replay"]
    if not replayed:
        return "PARTIAL"
    images = result["images"]
    counts = replayed["comparisons"]
    if set(counts) != set(PAIRS):
        raise ValueError("Missing or unexpected replay comparisons")
    valid_keys = {f"{level}:{kind}" for level in LEVELS for kind in KINDS}
    material = 0
    non_exact = 0
    for pair in PAIRS:
        comparison = counts[pair]
        if not comparison.keys() <= valid_keys or any(type(n) is not int or n < 0 for n in comparison.values()):
            raise ValueError("Invalid comparison counts")
        for level in LEVELS:
            if sum(n for key, n in comparison.items() if key.startswith(level + ":")) != images:
                raise ValueError("Comparison counts do not cover all Validation images")
            material += sum(comparison.get(f"{level}:{kind}", 0) for kind in KINDS[-2:])
            non_exact += images - comparison.get(f"{level}:ordered_exact", 0)
    for name in ("differing_preprocessed_images", "images_with_different_prediction_strings"):
        if type(replayed[name]) is not int or not 0 <= replayed[name] <= images:
            raise ValueError(f"Invalid image count: {name}")
    if material or replayed["differing_preprocessed_images"]:
        return "FAILED_EQUIVALENCE"
    if non_exact or replayed["images_with_different_prediction_strings"] or not result["submitted_csv"]:
        return "PARTIAL"
    return "SUCCESS"


def save_result(folder, result):
    folder.mkdir(parents=True, exist_ok=False)
    path = folder / "replay_summary.json"
    write_json(path, result)
    publish_receipt(folder, "manifest.json", [path], {"schema": 1, "run_id": result["run_id"]})


def verify_result(folder):
    path = folder / "replay_summary.json"
    if not verified_receipt(folder, "manifest.json", {"schema": 1, "run_id": "e1_yolov8n_30ep_v1"},
                            [path.name]):
        raise ValueError("Replay Summary missing or SHA-256/size mismatch")
    result = read_json(path)
    report = read_json(REPORT)
    if (result["images"] != report["validation_images"] or result["policy"] != POLICY
            or result["run_id"] != report["run_id"]
            or result["checkpoint_sha256"] != report["local_audit"]["checkpoint_sha256"]["weights/best.pt"]
            or result["source_sha256"]["evaluation_manifest"] != report["source_receipts_sha256"]["evaluation_manifest.json"]
            or (result["submitted_csv"] and result["submitted_csv"]["csv_sha256"] != SUBMISSION_SHA)):
        raise ValueError("Replay Summary disagrees with frozen E1 evidence")
    if result["status"] != classify(result):
        raise ValueError("Replay status disagrees with comparison counts")
    return result


def replay(project, rows, best, work):
    import numpy as np
    import torch
    import torchvision
    import ultralytics
    from PIL import Image
    from ultralytics import YOLO
    from ultralytics.data.loaders import LoadPilAndNumpy

    if not work.is_relative_to(Path("/content")) or work.is_relative_to(Path("/content/drive")):
        raise ValueError("Use a scratch directory on Colab SSD outside Drive")
    with audit_stage("Formal checkpoint SHA-256"):
        weight, model = checkpoint_source(project, "E1")
        if model["checkpoint_sha256"] != best:
            raise ValueError("Checkpoint differs from the formal Predictions")
    _, split = layout(project)
    raw = project / "stage_2"
    with audit_stage("Fixed split and Stage 2 annotations"):
        verified_split(split, read_json(REPO / "configs/E0.json")["rerun"], raw)
        if [(r["patientId"], r["group"]) for r in rows] != [
                (r["patientId"], r["class"]) for r in read_csv(split / "val_split.csv")]:
            raise ValueError("Saved Predictions differ from fixed Validation IDs/groups")
    archive, sidecar = cache_paths(project)
    with audit_stage("Cache inventory and E1 provenance"):
        _, provenance, members = inspect_cache(archive, sidecar, split)
        check_e1_cache(project, {"receipts": read_json(REPORT)["source_receipts_sha256"]}, provenance)
    with audit_stage("CUDA runtime and model loading"):
        verify_evaluation_runtime()
        detector = YOLO(str(weight))
    counts = {name: Counter() for name in PAIRS}
    csv_changed = pixel_changed = 0
    policy = {"floor": CANDIDATE_FLOOR, "nms_iou": NMS, "max_det": MAX_DET}
    replay_rows, replay_png = [], []
    dicom_digest = hashlib.sha256()
    png_seconds = dicom_seconds = 0.0
    last_progress = float("-inf")
    with TemporaryDirectory(prefix="e1-leaderboard-audit-", dir=work) as temporary:
        local = Path(temporary)
        names = [f"images/val/{row['patientId']}.png" for row in rows]
        require_ssd(local, archive.stat().st_size + sum(members[n] + 4096 for n in names))
        with audit_stage(f"Copy cache ZIP to SSD ({archive.stat().st_size:,} bytes)"):
            copy_progress(archive, local / "cache.zip", "Audit E1 cache")
        with audit_stage("Verify SSD cache ZIP SHA-256"):
            if sha256(local / "cache.zip", show_progress=True) != provenance["zip_sha256"]:
                raise ValueError("Formal cache ZIP SHA-256 mismatch")
        (local / "images/val").mkdir(parents=True)
        with audit_stage("Prepare reference PNG predictor"):
            reference = predictor(weight, local / "data.yaml", split / "val_split.csv",
                                  raw / "stage_2_train_labels.csv", policy)
        with ZipFile(local / "cache.zip") as cache:
            for start in range(0, len(rows), BATCH):
                batch = rows[start:start+BATCH]
                end = start + len(batch)
                label = f"{start:,}->{end:,}/{len(rows):,}"
                log_batch = perf_counter() - last_progress >= 10 or end == len(rows)
                if log_batch:
                    last_progress = perf_counter()
                ids = [r["patientId"] for r in batch]
                arrays = []
                with audit_stage(f"PNG extraction and Drive DICOM preparation {label}", announce=log_batch):
                    for pid in ids:
                        name = f"images/val/{pid}.png"
                        png = local / name
                        png.write_bytes(cache.read(name))
                        path = raw / "stage_2_train_images" / f"{pid}.dcm"
                        source = path.read_bytes()
                        dicom_digest.update(hashlib.sha256(source).digest())
                        size = dicom_dimensions(io.BytesIO(source))
                        if size != (1024, 1024):
                            raise ValueError("E1 formal Validation expects 1024 × 1024 DICOM")
                        prepared = prepare_image(io.BytesIO(source), size)
                        with Image.open(png) as cached:
                            pixel_changed += not np.array_equal(LoadPilAndNumpy([cached]).im0[0], prepared)
                        arrays.append(prepared)
                with audit_stage(f"PNG inference {label}", announce=log_batch):
                    tick = perf_counter()
                    png_rows = reference(ids)
                    png_seconds += perf_counter() - tick
                with audit_stage(f"DICOM inference {label}", announce=log_batch):
                    tick = perf_counter()
                    results = detector.predict(arrays, imgsz=IMAGE_SIZE, conf=CANDIDATE_FLOOR,
                                               iou=NMS, max_det=MAX_DET, batch=BATCH, device=0, verbose=False)
                    dicom_seconds += perf_counter() - tick
                if log_batch:
                    audit_log(f"[Replay throughput] PNG {end:,}/{len(rows):,} {end/png_seconds:.2f} images/sec"
                              f" | DICOM {end:,}/{len(rows):,} {end/dicom_seconds:.2f} images/sec")
                for saved, png, predicted in zip(batch, png_rows, results, strict=True):
                    if (saved["patientId"], saved["group"], saved["gt"]) != (
                            png["patientId"], png["group"], png["gt"]):
                        raise ValueError("Formal saved rows disagree with original GT")
                    if predicted.orig_shape != (IMAGE_SIZE, IMAGE_SIZE):
                        raise ValueError("Unexpected leaderboard model coordinate frame")
                    current = [[s, int(c), 2*x, 2*y, 2*(xx-x), 2*(yy-y)]
                               for (x, y, xx, yy), s, c in zip(predicted.boxes.xyxy.cpu().tolist(),
                                   predicted.boxes.conf.cpu().tolist(), predicted.boxes.cls.cpu().tolist(),
                                   strict=True)]
                    replay_rows.append({**saved, "predictions": current})
                    replay_png.append(png)
                    r, p = saved["predictions"], png["predictions"]
                    for key, left, right in (("archive_vs_png", r, p), ("archive_vs_dicom", r, current),
                                             ("png_vs_dicom", p, current)):
                        for label, minimum in (("candidate_floor", CANDIDATE_FLOOR),
                                               ("strict_operating_point", BASE_CONFIDENCE)):
                            status = compare([x for x in left if x[0] > minimum],
                                             [x for x in right if x[0] > minimum])
                            counts[key][f"{label}:{status}"] += 1
                    csv_changed += prediction_string(native_boxes(r), (1024, 1024), BASE_CONFIDENCE) != (
                        prediction_string(native_boxes(current), (1024, 1024), BASE_CONFIDENCE))
    with audit_stage("PNG and DICOM diagnostics, AP and serialization"):
        png_metrics = rounding_effect(replay_png)
        dicom_metrics = rounding_effect(replay_rows)
    return {"differing_preprocessed_images": pixel_changed, "comparisons": counts,
            "images_with_different_prediction_strings": csv_changed,
            "replayed_png": png_metrics,
            "replayed_dicom": dicom_metrics,
            "inference_call_seconds": {"png": png_seconds, "dicom": dicom_seconds},
            "source_sha256": {"cache_zip": provenance["zip_sha256"], "cache_sidecar": sha256(sidecar),
                              "split_manifest": sha256(split / "manifest.json"),
                              "validation_split": sha256(split / "val_split.csv"),
                              "stage_2_labels": sha256(raw / "stage_2_train_labels.csv"),
                              "validation_dicom_digest_of_binary_sha256_in_split_order": dicom_digest.hexdigest()},
            "runtime": {"python": platform.python_version(), "torch": torch.__version__,
                        "torchvision": torchvision.__version__, "cuda": torch.version.cuda,
                        "ultralytics": ultralytics.__version__, "gpu": torch.cuda.get_device_name(0),
                        "numpy": np.__version__, "Pillow": version("Pillow"), "pydicom": version("pydicom"),
                        "opencv-python": version("opencv-python")}}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--project", type=Path)
    cli.add_argument("--archive", type=Path, help="Optional formal E1 Evaluation ZIP")
    cli.add_argument("--receipt", type=Path, help="Formal upper Manifest for --archive")
    cli.add_argument("--submission-run", type=Path, help="Private actual E1 CSV and receipt")
    cli.add_argument("--replay", action="store_true")
    cli.add_argument("--work", type=Path, default=Path("/content"))
    cli.add_argument("--output", type=Path, help="Fresh private run directory under leaderboard/replay-audits")
    cli.add_argument("--verify-run", type=Path, help="Verify and parse a saved Replay Summary without GPU")
    args = cli.parse_args()
    try:
        if args.verify_run:
            print(json.dumps(verify_result(args.verify_run), indent=2, allow_nan=False))
            return
        if bool(args.archive) != bool(args.receipt) or (not args.project and (not args.archive or args.replay)):
            cli.error("Provide archive+receipt for offline mode, or the private --project")
        if args.output:
            if not args.project:
                cli.error("--output requires a private --project")
            project = args.project.resolve()
            parent = (project / "leaderboard/replay-audits").resolve()
            args.output = args.output.resolve()
            if (parent != project / "leaderboard/replay-audits" or args.output.parent != parent
                    or args.output.exists() or args.output.is_relative_to(REPO)):
                raise ValueError("Choose a fresh private directory directly under leaderboard/replay-audits")
        audit_log("[E1 Replay Audit] START")
        if args.replay:
            with audit_stage("GPU preflight"):
                gpu_check()
        with audit_stage("Formal Evaluation Manifest and Predictions"):
            rows, best = load_reference(args.project, args.archive, args.receipt)
        audit_log(f"[Formal reference] {len(rows):,} Validation images verified")
        upper = args.receipt or layout(args.project)[0] / "evaluation_manifest.json"
        upper_receipt = read_json(upper)
        with audit_stage("Archived reference diagnostics and rounding"):
            archived_metrics = rounding_effect(rows)
        result = {"run_id": "e1_yolov8n_30ep_v1", "images": len(rows), "checkpoint_sha256": best,
                  "policy": POLICY, "source_sha256": {"evaluation_manifest": sha256(upper),
                      "formal_predictions": upper_receipt["files"]["evaluation/predictions.jsonl"]["sha256"],
                      "audit_code": sha256(Path(__file__)), "submission_code": sha256(REPO / "src/leaderboard.py")},
                  "archived_validation_only": archived_metrics, "replay": None,
                  "submitted_csv": None}
        if args.submission_run:
            with audit_stage("Submitted CSV and receipt SHA-256"):
                result["submitted_csv"] = submission_receipt(args.submission_run, best)
        if args.replay:
            result["replay"] = replay(args.project, rows, best, args.work.resolve())
        result["status"] = classify(result)
        if args.output:
            with audit_stage("Save replay summary and receipt"):
                save_result(args.output, result)
        print(json.dumps(result, indent=2, allow_nan=False))
    except (OSError, ValueError, KeyError, RuntimeError) as error:
        cli.exit(1, f"Audit stopped: {error}\n")


if __name__ == "__main__":
    main()
