"""Model capacity experiment entry point using the E1 Colab workflow."""
import hashlib
import json
import platform

from . import e1
from .analysis import GROUPS, checked_history, elapsed_from_history, read_csv, read_json
from .dataset import sha256
from .progress import event
from .run import valid_snapshot

REPO = e1.REPO
CONFIG = "configs/E2.json"
BASELINE = "results/E1/report-manifest.json"
MODEL = "yolov8s.pt"


def receipt_file(path, checksums, key):
    expected = checksums[key]
    if not path.is_file():
        raise FileNotFoundError(f"Provide the original verified E1 artifact at {path}")
    if sha256(path) != expected:
        raise ValueError(f"E1 artifact does not match its verified SHA-256: {key}")
    return path


def baseline_data(params, e0, project):
    report = REPO / BASELINE
    receipt = read_json(report)
    config = read_json(REPO / CONFIG)
    if (receipt["run_id"] != e1.RUN_ID or config["baseline"] != e1.RUN_ID
            or config["training_source"] != BASELINE or not receipt["stage_status"].startswith("BACKUP_COMPLETE")
            or receipt["local_audit"]["verified_final_manifest_entries"] != 47
            or receipt["local_audit"]["total_final_manifest_entries"] != 47
            or receipt["split_version"] != config["split_version"]
            or receipt["split_version"] != e0["split_version"]
            or receipt["split_hashes"] != e0["split_hashes"]
            or receipt["source_csv_hashes"] != e0["source_csv_hashes"]
            or (receipt["train_images"], receipt["validation_images"]) != (21347, 5337)
            or receipt["training"] != params):
        raise ValueError("E2 must match the verified E1 run, split and training settings")
    names = ("metrics.json", "group_errors.csv", "results.csv", "threshold_sweep.csv")
    checksums = {name: receipt["results"][name]["sha256"] for name in names}
    metrics, errors, results, sweep = [receipt_file(report.parent / name, checksums, name) for name in names]
    groups = {
        row["group"]: {"group": row["group"], **{key: int(row[key]) for key in ("images", "tp", "fp", "fn")},
                       "fp_per_image": float(row["fp_per_image"])}
        for row in read_csv(errors)
    }
    if set(groups) != set(GROUPS) or sum(row["images"] for row in groups.values()) != receipt["validation_images"]:
        raise ValueError("Invalid E1 group evidence")
    history = checked_history(read_csv(results), e1.EPOCHS)
    complete = receipt["training_complete"]
    evaluation = receipt["evaluation_settings"]
    elapsed = complete.get("checkpointed_elapsed_seconds")
    capacity = {"peak_allocated_bytes": complete.get("gpu_peak_allocated_bytes"),
                "total_training_seconds": elapsed,
                "seconds_per_epoch": elapsed / e1.EPOCHS if elapsed is not None else None}
    private = project / "E1/runs" / e1.RUN_ID
    # Optional verified receipts supply E1 measurements without loading its checkpoint.
    final = private / "result_manifest.json"
    checks = receipt["source_receipts_sha256"]
    if final.is_file() and sha256(final) == checks["result_manifest.json"]:
        capacity["checkpoint_bytes"] = read_json(final)["files"]["weights/best.pt"]["bytes"]
    return {"source": {BASELINE: sha256(report), **checksums, "capacity": capacity},
            "splits": receipt["split_hashes"], "metrics": read_json(metrics), "groups": groups,
            "history": history, "best_epoch": complete["best_epoch"],
            "sweep": [{key: float(row[key]) for key in ("confidence", "precision", "recall", "f1")}
                      for row in read_csv(sweep)],
            "timing": elapsed_from_history(history) if complete.get("single_process") else None,
            "diagnosis": evaluation, "evaluation": evaluation, "capacity": capacity,
            "environment": receipt["environment"], "receipts": checks}


def check_e1_cache(project, baseline, provenance):
    private = project / "E1/runs" / e1.RUN_ID / "run_config.json"
    original = read_json(receipt_file(private, baseline["receipts"], "run_config.json"))
    # Identical serialization to dataset.write_json on the original Colab Linux filesystem.
    marker = (json.dumps(provenance, ensure_ascii=False, indent=2) + "\n").encode()
    if hashlib.sha256(marker).hexdigest() != original["dataset_provenance"].get("cache_manifest.json"):
        raise ValueError("The current ZIP/sidecar does not reproduce the cache marker recorded by E1")


def verify_smoke(run):
    e1.execute_verify(run, 1, {"experiment": "E2", "smoke": True})
    run_config = run / "run_config.json"
    smoke = read_json(run_config)
    snapshot = valid_snapshot(run, sha256(run_config), 1)
    evidence = read_json(snapshot[1] / "saved.json") if snapshot else {}
    if (smoke["model"] != MODEL or smoke["run_id"] != run.name
            or evidence.get("full_batch") != 32 or evidence.get("image_size") != 512
            or not evidence.get("gpu_peak_allocated_bytes")):
        raise ValueError("E2 Smoke lacks verified evidence of a 512px / batch 32 training step")
    return smoke, evidence


def check_smoke(project, revision, params, provenance):
    import torch
    import torchvision

    config = read_json(REPO / CONFIG)
    run = project / "E2/smoke/runs" / config["smoke"]["run_id"]
    smoke, evidence = verify_smoke(run)
    runtime = {"gpu": torch.cuda.get_device_name(0), "torch": str(torch.__version__),
               "torchvision": torchvision.__version__, "python": platform.python_version()}
    if (smoke["revision"] != revision or smoke["training"] != {**params, "epochs": 1}
            or any(smoke["environment"].get(key) != value for key, value in runtime.items())
            or evidence.get("dataset_zip_sha256") != provenance["zip_sha256"]):
        raise ValueError("Run and verify E2 Smoke at 512px / batch 32 with this code, GPU runtime and cache")
    event("[Smoke Gate] verified 512px / batch 32 checkpoint and evaluation on the matching GPU runtime")


def main(argv=None):
    config = read_json(REPO / CONFIG)
    smoke = config["smoke"]
    quotas = (tuple(smoke["train_per_group"]), tuple(smoke["validation_per_group"]))
    if config["model"] != MODEL or tuple(map(sum, quotas)) != (32, 6):
        raise ValueError("E2 requires YOLOv8s weights and a 32/6 smoke split")
    profile = {"name": "E2", "run_id": config["run_id"], "smoke_id": smoke["run_id"],
               "model": MODEL, "quotas": quotas, "sources": ("src/e2.py", CONFIG, BASELINE),
               "baseline": baseline_data, "check_cache": check_e1_cache, "gate": check_smoke,
               "verify_smoke": verify_smoke}
    try:
        e1.main(argv, profile=profile)
    except RuntimeError as error:
        if "out of memory" in str(error).lower():
            raise RuntimeError("E2 GPU memory test failed. Stop and review GPU options; batch stays at 32.") from error
        raise


if __name__ == "__main__":
    main()
