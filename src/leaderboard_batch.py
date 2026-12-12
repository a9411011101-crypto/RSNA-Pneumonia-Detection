"""Private Stage 2 archives and batch submission export, reusing the original pipeline."""
import argparse
import csv
import hashlib
import io
import json
import math
import platform
from importlib.metadata import version
from pathlib import Path
from time import perf_counter
from zipfile import ZipFile

from . import leaderboard as lb
from .analysis import publish_receipt, read_json, verified_receipt
from .dataset import atomic_output, sha256, write_json
from .e5_classifier import verify_frozen
from .e5_fusion import accepted, digest, verify_freeze
from .hidden_test_audit import distribution
from .leaderboard_audit import load_reference, native_boxes
from .progress import event, remaining_time, run_log, stage, work_progress

BASE_MODELS = ("E1", "E2", "E4-R", "E4-H", "E5-B")
E1_CSV_SHA = "3219ed74abf611d05dc69267ce5d18dfef58c2982920b9675ad066bea7173e57"
FREEZE = lb.REPO / "results/E5/calibration"
FROZEN_SHA = "76fce9556c26a0d2f89483bd604442977ff8c207b374490f91a7059ce582899f"


def sources(project, models, e0_archive=None, work=None):
    verified = {}
    for model in models:
        if model == "E5-B":
            folder = project / "E5/classifier/resnet18-train-only-v1"
            report = read_json(lb.REPO / "results/E5/report-manifest.json")
            if report["status"] != "COMPLETED" or sha256(folder / "training_manifest.json") != report["training_manifest_sha256"]:
                raise ValueError("Original E5-B classifier receipt differs")
            original = verify_frozen(folder)
            if original["files"]["best.pt"] != report["best_checkpoint_sha256"]:
                raise ValueError("E5-B weight differs from the accepted Run")
            verified[model] = (folder / "best.pt", {"checkpoint_sha256": report["best_checkpoint_sha256"],
                                                   "checkpoint_source_receipt_sha256": report["training_manifest_sha256"],
                                                   "run_id": folder.name, "model": model})
        elif model == "E0-Rerun":
            verified[model] = e0_source(e0_archive, work)
        else:
            if model in ("E1", "E2"):
                evaluation = read_json(lb.REPO / "results" / model / "report-manifest.json")["evaluation_settings"]
                actual = tuple(evaluation[k] for k in ("confidence", "floor", "nms_iou", "max_det"))
            else:
                proof = project / "E4/training/formal-e4-v1/evaluation/protocol.json"
                evaluation = read_json(proof)["protocol"]
                actual = tuple(evaluation[k] for k in ("primary_confidence_strictly_above", "saved_candidate_floor",
                                                      "nms_iou", "max_det"))
            if actual != (.10, .001, .70, 300):
                raise ValueError(f"{model} saved evaluation policy differs")
            verified[model] = lb.checkpoint_source(project, model)
            if model in ("E4-R", "E4-H"):
                root = verified[model][0].parent
                protocol = read_json(root / "protocol.json")
                if ((protocol.get("run_id"), protocol.get("arm"), protocol.get("formal"))
                        != ("formal-e4-v1", model, True)
                        or not verified_receipt(root, "epoch-5.json", protocol, ["epoch-5.pt"])):
                    raise ValueError(f"{model} private final checkpoint receipt failed verification")
    return verified


def e0_source(path, work):
    """Accept the original SSD bundle with the published figure and final last.pt anchors."""
    if path is None:
        raise FileNotFoundError("Provide the original E0 SSD export ZIP")
    run = "e0_rerun_ssd_v1"
    anchors = {"evaluation/E0_training_curves.png": "fe4f28c92381f2b7e4996939fc71e6d241cb45656aa9b7022a637b04f5ecfe90",
               "weights/last.pt": "716e4f3f3e2cedc6b694f4b37e441ede7527e7220ebdee7959f564c7e73e03f2"}
    with ZipFile(path) as bundle:
        if len(bundle.namelist()) != len(set(bundle.namelist())):
            raise ValueError("Duplicate E0 ZIP member")
        def read(name):
            return bundle.read(f"{run}/{name}")
        if any(hashlib.sha256(read(name)).hexdigest() != sha for name, sha in anchors.items()):
            raise ValueError("E0 SSD export differs from the archived calibration anchors")
        raw = read("training_complete.json")
        complete = json.loads(raw)
        weight = read("weights/best.pt")
        sha = hashlib.sha256(weight).hexdigest()
        recorded = (complete.get("best_sha256") or complete.get("best_pt_sha256")
                    or complete.get("artifacts", {}).get("weights/best.pt") or
                    complete.get("files", {}).get("weights/best.pt"))
        if isinstance(recorded, dict):
            recorded = recorded.get("sha256")
        expected_split = read_json(lb.REPO / "configs/E0.json")["rerun"]["split_hashes"]
        if (recorded != sha or complete.get("epochs") != 10
                or complete.get("split_hashes") != expected_split):
            raise ValueError("E0 SSD completion marker does not bind the original best.pt and 10 epochs")
    work.mkdir(parents=True, exist_ok=True)
    target = work / f"e0-{sha}.pt"
    if not target.exists():
        with atomic_output(target) as pending:
            pending.write_bytes(weight)
    if sha256(target) != sha:
        raise ValueError("E0 staged weight differs")
    return target, {"model": "E0-Rerun", "run_id": run, "checkpoint_sha256": sha,
                    "checkpoint_source_receipt_sha256": hashlib.sha256(raw).hexdigest()}


def policy():
    path = FREEZE / "freeze_manifest.json"
    if sha256(path) != FROZEN_SHA:
        raise ValueError("E5-C Freeze does not match the formal version")
    choices = verify_freeze(FREEZE)["selection"]["arms"]
    result = {k: v["parameters"] for k, v in choices.items()}
    if result["D0"] != result["D1"] or result["D0"] != {"t": .10}:
        raise ValueError("Frozen D0/D1 differ")
    return result


def read_batch(path, ids, identity, validator=None):
    record = read_json(path)
    rows = record["rows"]
    if (record["provenance"] != digest(identity) or record["sha256"] != digest(rows)
            or [row["patientId"] for row in rows] != ids):
        raise ValueError("Archive batch provenance or inventory differs")
    if validator is not None:
        validator(rows, ids)
        return rows
    for row in rows:
        if len(row["size"]) != 2 or any(type(v) is not int or v <= 0 for v in row["size"]):
            raise ValueError("Invalid native image dimensions")
        if "boxes" in row:
            boxes = row["boxes"]
            if len(boxes) > lb.MAX_DET or any(len(b) != 5 or not all(map(math.isfinite, b))
                    or not lb.CANDIDATE_FLOOR <= b[0] <= 1 for b in boxes):
                raise ValueError("Invalid archived detector candidates")
        elif not (math.isfinite(row["logit"]) and 0 <= row["probability"] <= 1 and math.isclose(
                row["probability"], 1 / (1 + math.exp(-min(700, max(-700, row["logit"])))), abs_tol=1e-7)):
            raise ValueError("Invalid archived classifier score")
    return rows


def batches(folder, settings, ids, predictor=None, *, validator=None):
    size = settings["batch"]
    groups = [(f"batch-{i//size:05d}.json", ids[i:i+size]) for i in range(0, len(ids), size)]
    paths = [folder / name for name, _ in groups]
    complete = (folder / "manifest.json").exists()
    if complete and not verified_receipt(folder, "manifest.json", settings, [p.name for p in paths]):
        raise ValueError("Completed prediction archive failed verification")
    if not complete and predictor is None:
        raise ValueError("Prediction archive is incomplete; finish inference before rendering")
    rows = []
    times = []
    with work_progress(settings["model"], len(paths)) as advance:
        for i, (path, (_, batch)) in enumerate(zip(paths, groups, strict=True), 1):
            started = perf_counter()
            if not path.exists():
                items = predictor(batch)
                if validator is not None:
                    validator(items, batch)
                write_json(path, {"provenance": digest(settings), "sha256": digest(items), "rows": items})
            rows.extend(read_batch(path, batch, settings, validator))
            times.append(perf_counter()-started)
            advance(images=f"{len(rows)}/{len(ids)}", eta_s=f"{remaining_time(times,len(paths)-i):.1f}")
    if not complete:
        publish_receipt(folder, "manifest.json", paths, settings)
        if not verified_receipt(folder, "manifest.json", settings, [p.name for p in paths]):
            raise ValueError("Prediction archive write did not verify")
    event(f"[{settings['model']}] {len(rows)} archived rows, receipt verified")
    return rows


def detector_batches(model, weight, project, images, sizes):
    import torch
    detector = lb.detector_for(model, weight, project)
    torch.cuda.reset_peak_memory_stats()

    def infer(ids):
        prepared = [lb.prepare_image(images / f"{pid}.dcm", sizes[pid]) for pid in ids]
        results = detector.predict(prepared, imgsz=512, conf=.001, iou=.70, max_det=300,
                                   batch=16, device=0, verbose=False)
        rows = []
        for pid, prediction in zip(ids, results, strict=True):
            if prediction.orig_shape != (512, 512):
                raise ValueError("Detector coordinate frame changed")
            rows.append({"patientId": pid, "size": list(sizes[pid]),
                         "boxes": [[s, *xyxy] for s, xyxy in zip(prediction.boxes.conf.cpu().tolist(),
                                                               prediction.boxes.xyxy.cpu().tolist(), strict=True)]})
        return rows
    return infer


def classifier_batches(weight, images, sizes):
    import torch
    from PIL import Image
    from torchvision import transforms as T
    from torchvision.models import resnet18
    model = resnet18(weights=None)
    model.fc = torch.nn.Linear(model.fc.in_features, 1)
    model.load_state_dict(torch.load(weight, map_location="cpu", weights_only=True), strict=True)
    model.cuda().eval()
    torch.cuda.reset_peak_memory_stats()
    transform = T.Compose([T.Resize((224, 224), antialias=True), T.ToTensor(),
                           T.Normalize([.485, .456, .406], [.229, .224, .225])])

    def infer(ids):
        batch = torch.stack([transform(Image.fromarray(lb.prepare_image(images / f"{pid}.dcm", sizes[pid])))
                             for pid in ids])
        with torch.inference_mode():
            logits = model(batch.cuda()).flatten().float()
        return [{"patientId": pid, "size": list(sizes[pid]), "logit": logit, "probability": p}
                for pid, logit, p in zip(ids, logits.cpu().tolist(), logits.sigmoid().cpu().tolist(), strict=True)]
    return infer


def model_settings(model, provenance, common):
    return {**provenance, **common, "batch": 64 if model == "E5-B" else 16,
            "candidate_floor": None if model == "E5-B" else .001,
            "nms_iou": None if model == "E5-B" else .70, "max_det": None if model == "E5-B" else 300,
            "coordinates": "512x512 XYXY; native width,height stored per image; array order is candidate rank",
            "preprocessing": ("e5-png-square224-bilinear-imagenet-v1" if model == "E5-B"
                              else "native uint8 Pillow bilinear 512; repeat grayscale to three channels")}


def run_inference(args, target, verified, ids, identity):
    import torch
    from .e1 import verify_evaluation_runtime
    runtime = {"python": platform.python_version(), "cuda": torch.version.cuda,
               "gpu": torch.cuda.get_device_name(), **{n: version(n) for n in
               ("torch", "torchvision", "ultralytics", "numpy", "Pillow", "pydicom")}}
    if runtime["Pillow"] != "11.3.0" or runtime["pydicom"] != "3.0.1":
        raise RuntimeError("Use the formal Pillow 11.3.0 / pydicom 3.0.1 environment")
    common = {**identity, "runtime": runtime, "base_git": lb.revision(args.commit),
              "batch_code_sha256": sha256(Path(__file__))}
    configurations = {model: model_settings(model, proof, common) for model, (_, proof) in verified.items()}
    pending = []
    for model, settings in configurations.items():
        root = target / "archives" / model
        if (root / "manifest.json").is_file():
            batches(root, settings, ids)
        else:
            pending.append(model)
    if pending:
        verify_evaluation_runtime()
        with lb.dicoms(args.test, ids, args.work) as (images, staged):
            if staged.get("test_zip_sha256") != identity["test_zip_sha256"]:
                raise ValueError("Staged ZIP differs from the selected official input")
            sizes = {pid: lb.dicom_dimensions(images / f"{pid}.dcm") for pid in ids}
            for model in pending:
                with stage("Archive inference", model):
                    weight = verified[model][0]
                    if sha256(weight) != verified[model][1]["checkpoint_sha256"]:
                        raise ValueError("Checkpoint changed before inference")
                    infer = (classifier_batches(weight, images, sizes) if model == "E5-B" else
                             detector_batches(model, weight, args.project, images, sizes))
                    batches(target / "archives" / model, configurations[model], ids, infer)
                    if sha256(weight) != verified[model][1]["checkpoint_sha256"]:
                        raise ValueError("Checkpoint changed during inference")
                    event(f"[{model}] Peak CUDA allocated: {torch.cuda.max_memory_allocated()/2**30:.2f} GiB")
                    del infer
                    torch.cuda.empty_cache()


def strings(rows, method, config, probabilities=None):
    for row in rows:
        pid, size = row["patientId"], row["size"]
        boxes = [[box[0], 0, *box[1:]] for box in row["boxes"]]
        selected = accepted(boxes, probabilities[pid] if probabilities is not None else 0., method, config)
        ordered = sorted(selected, key=lambda item: -item[1][0]) if method == "F2" else selected
        threshold = (config["low"] if probabilities[pid] >= config["g"] else config["high"]
                     ) if method == "F3" else config["t"]
        yield pid, lb.prediction_string(((box[0], box[2:]) for _, box in ordered), size, threshold)


def csv_bytes(rows):
    stream = io.StringIO(newline="")
    writer = csv.writer(stream)
    writer.writerow(lb.FIELDS)
    writer.writerows(rows)
    return stream.getvalue().encode()


def verify_alias(reference, equivalent):
    if (list(map(tuple, reference)) != list(map(tuple, equivalent))
            or hashlib.sha256(csv_bytes(reference)).digest() != hashlib.sha256(csv_bytes(equivalent)).digest()):
        raise ValueError("PredictionString or serialized SHA-256 differs for proposed alias")


def render(root, ids, identity, models, project, verified=None):
    frozen = policy()
    archives, proofs = {}, {}
    for model in models:
        path = root / "archives" / model
        receipt = read_json(path / "manifest.json")
        settings = receipt["settings"]
        if any(settings.get(k) != v for k, v in identity.items()) or settings.get("model") != model:
            raise ValueError("Archives do not share the same official Test source")
        if verified is not None and any(settings.get(k) != v for k, v in verified[model][1].items()):
            raise ValueError("Archive checkpoint provenance differs from the formal Run")
        expected = {"batch": 64 if model == "E5-B" else 16,
                    "candidate_floor": None if model == "E5-B" else .001,
                    "nms_iou": None if model == "E5-B" else .70,
                    "max_det": None if model == "E5-B" else 300}
        if any(settings.get(k) != v for k, v in expected.items()):
            raise ValueError("Prediction archive settings differ from the formal recipe")
        archives[model] = batches(path, settings, ids)
        if any(("boxes" in row) == (model == "E5-B") for row in archives[model]):
            raise ValueError("Archive payload type differs from its model")
        proofs[model] = {"archive_manifest_sha256": sha256(path / "manifest.json"),
                         "checkpoint_sha256": settings["checkpoint_sha256"]}
    sizes = {r["patientId"]: r["size"] for r in archives["E1"]}
    if any(r["size"] != sizes[r["patientId"]] for rows in archives.values() for r in rows):
        raise ValueError("Archives disagree on native image dimensions")
    probabilities = {r["patientId"]: r["probability"] for r in archives["E5-B"]}
    folder = root / "submissions"
    index = {}
    scope = {"test": identity, "freeze_sha256": FROZEN_SHA}
    specs = [(m, m, "D0") for m in models if m != "E5-B"]
    specs.extend((f"E5-{m}", "E1", m) for m in ("F1", "F2", "F3"))
    from tempfile import TemporaryDirectory
    with TemporaryDirectory() as temp:
        for name, model, method in specs:
            parameters = frozen[method]
            rows = list(strings(archives[model], method, parameters, probabilities))
            validation_floor = min(parameters["low"], parameters["high"]) if method == "F3" else parameters["t"]
            payload = csv_bytes(rows)
            candidate = Path(temp) / "submission.csv"
            candidate.write_bytes(payload)
            checks = lb.validate(candidate, ids, sizes, validation_floor)
            if method == "F2" and any(
                    scores != sorted(scores, reverse=True) for _, text in rows
                    for scores in [[float(v) for v in text.split()[::5]]]):
                raise ValueError("F2 output is unsorted")
            path = folder / name / f"{name}-stage2.csv"
            settings = {**scope, **proofs[model], "method": method, "parameters": parameters,
                        "classifier": proofs["E5-B"] if method.startswith("F") else None,
                        "archived_candidates": sum(len(r["boxes"]) for r in archives[model]), **checks}
            receipt = path.parent / "manifest.json"
            if receipt.exists() and not verified_receipt(path.parent, receipt.name, settings, [path.name]):
                raise ValueError(f"{name} submission receipt differs")
            if not receipt.exists():
                if path.exists() and path.read_bytes() != payload:
                    raise FileExistsError(f"Preserving mismatched submission: {name}")
                if not path.exists():
                    with atomic_output(path) as pending:
                        pending.write_bytes(payload)
                publish_receipt(path.parent, receipt.name, [path], settings)
            if not verified_receipt(path.parent, receipt.name, settings, [path.name]):
                raise ValueError(f"{name} submission receipt failed verification")
            index[name] = {"file": path.relative_to(root).as_posix(), "status": "CSV_VALIDATED", **settings,
                           "distribution": distribution(rows, sizes)}
        base = lb.table(root / index["E1"]["file"])
        e3 = read_json(lb.REPO / "results/E3/phase2/selection.json")["selected"]["E1"]
        s2 = read_json(lb.REPO / "results/S2/selection.json")
        if e3["nms_iou"] != .70 or e3["confidence"] != .10 or s2["factor"] != 1.0:
            raise ValueError("E3/S2 settings are not identity operations on E1")
        for alias, name in (("E3-Selected", "D0"), ("S2-Selected", "D0"), ("E5-D0", "D0"), ("E5-D1", "D1")):
            verify_alias(base, list(strings(archives["E1"], name, frozen[name])))
            index[alias] = {**index["E1"], "alias_of": "E1", "status": "ALIASED_IDENTICAL"}
    historical = project / "leaderboard/e1-stage2-v1/submission.csv"
    matching = index["E1"]["submission_csv_sha256"] == E1_CSV_SHA
    if historical.is_file() and sha256(historical) == E1_CSV_SHA and matching:
        verify_alias(base, lb.table(historical))
    index["E1"]["historical_csv_sha256_matches"] = matching
    index["E1"]["historical_original_available"] = historical.is_file() and sha256(historical) == E1_CSV_SHA
    for entry in index.values():
        if entry.get("alias_of") == "E1":
            entry["historical_link_verified_by_csv_hash"] = matching
    index["E1"]["status"] = "REUSE_HISTORICAL_SUBMISSION" if matching else "REVIEW_E1_REPLAY_DIFFERENCE"
    index["E0-Historical"] = {"status": "HISTORICAL_SCORE_ONLY"}
    if "E0-Rerun" not in index:
        index["E0-Rerun"] = {"status": "AWAITING_VERIFIED_ORIGINAL_E0_EXPORT"}
    write_json(root / "submission_index.json", index)
    tracking = root / "external_evaluation_summary.csv"
    if not tracking.exists():
        with (lb.REPO / "results/external/score_template.csv").open(newline="", encoding="utf-8") as stream:
            reader = csv.DictReader(stream)
            fields, tracked = reader.fieldnames, list(reader)
        for row in tracked:
            entry = index[row["experiment"]]
            if not row["submission_csv_sha256"] and entry.get("submission_csv_sha256"):
                if not entry.get("alias_of") or entry["historical_link_verified_by_csv_hash"]:
                    row["submission_csv_sha256"] = entry["submission_csv_sha256"]
            if not row["checkpoint_sha256"] and entry.get("checkpoint_sha256"):
                row["checkpoint_sha256"] = entry["checkpoint_sha256"]
            if not row["public_score"] and not row["private_score"]:
                row["status"] = entry["status"]
        with atomic_output(tracking) as pending, pending.open("w", newline="", encoding="utf-8") as stream:
            writer = csv.DictWriter(stream, fields)
            writer.writeheader()
            writer.writerows(tracked)
    for name, entry in index.items():
        event(f"[CSV] {name}: {entry['status']} | rows={entry.get('rows')} | SHA-256={entry.get('submission_csv_sha256')}")


def compare_distributions(root, project, sample):
    """Compare the private same-policy E1/E5 archives without using Test labels."""
    from .analysis import read_predictions
    from .e5_classifier import verify_run
    from .rsna_ap import score
    from .s2_scaling import split_rows

    index = read_json(root / "submission_index.json")
    test = index["E1"]["test"]
    ids = lb.sample_ids(sample)
    if len(ids) != 3000 or len(ids) != test["images"]:
        raise ValueError("Stage 2 distribution comparison requires 3000 unique sample IDs")
    if sha256(sample) != test["sample_sha256"]:
        raise ValueError("Stage 2 sample SHA-256 differs from the submission receipt")

    def check_submission(name):
        entry = index[name]
        path = root / entry["file"]
        if not verified_receipt(path.parent, "manifest.json", required=[path.name]) or (
                sha256(path) != entry["submission_csv_sha256"]):
            raise ValueError(f"{name} private submission failed verification")
        if [patient_id for patient_id, _ in lb.table(path)] != ids:
            raise ValueError(f"{name} submission IDs or sample order differ")

    rows, e1_weight = load_reference(project, None, None)
    classifier = project / "E5/classifier/resnet18-train-only-v1"
    verify_run(classifier, project / "E3/runs/e3_confidence_phase1_v1/private_split.json")
    with (classifier / "classification_scores.csv").open(newline="", encoding="utf-8") as stream:
        p = {row["patientId"]: float(row["lung_opacity_score"]) for row in csv.DictReader(stream)}
    val = [{"patientId": r["patientId"], "size": [1024, 1024],
            "boxes": [[s, *box] for s, box in native_boxes(r["predictions"])]} for r in rows]
    sizes = {r["patientId"]: r["size"] for r in val}
    config = policy()
    output = {}
    for name, method in (("E1", "D0"), ("E5-F1", "F1"), ("E5-F2", "F2"), ("E5-F3", "F3")):
        entry = index[name]
        check_submission(name)
        output[name] = {"validation": distribution(list(strings(val, method, config[method], p)), sizes),
                        "hidden_test": entry["distribution"]}
    e1_root, fixed_split = lb.layout(project)
    split_path = project / "E3/runs/e3_confidence_phase1_v1/private_split.json"
    _, holdout = split_rows(rows, split_path, e1_root / "evaluation_manifest.json", e1_weight)
    holdout_ids = {r["patientId"] for r in holdout}
    gt_inventory = {row["patientId"]: (row["group"], row["gt"]) for row in rows}
    original_order = [row["patientId"] for row in csv.DictReader(
        (fixed_split / "val_split.csv").read_text(encoding="utf-8-sig").splitlines())]
    e4_root = project / "E4/training/formal-e4-v1/evaluation"
    common_holdout = {}
    for arm in ("E4-R", "E4-H"):
        folder = e4_root / arm
        if not (folder / "predictions_manifest.json").is_file() or not (folder / "predictions.jsonl").is_file():
            common_holdout[arm] = {"status": "FORMAL_VALIDATION_PREDICTIONS_NOT_AVAILABLE"}
            continue
        if sha256(e4_root / "protocol.json") != lb.E4_PROTOCOL_SHA:
            raise ValueError("E4 evaluation protocol differs")
        e4_protocol = read_json(e4_root / "protocol.json")
        if not verified_receipt(folder, "predictions_manifest.json",
                                {"evaluation": e4_protocol, "arm": arm}, ["predictions.jsonl"]):
            raise ValueError("E4 validation predictions receipt failed")
        predictions = read_predictions(folder / "predictions.jsonl", original_order)
        if {row["patientId"]: (row["group"], row["gt"]) for row in predictions} != gt_inventory:
            raise ValueError("E4 validation IDs or GT differ from E1")
        common_holdout[arm] = {**score([r for r in predictions if r["patientId"] in holdout_ids], .10),
                               "predictions_sha256": sha256(folder / "predictions.jsonl"),
                               "e3_split_sha256": sha256(split_path)}
        archive_rows = [{"patientId": row["patientId"], "boxes": [[s, *box] for s, box in native_boxes(row["predictions"])],
                         "size": [1024, 1024]} for row in predictions]
        check_submission(arm)
        output[arm] = {"validation": distribution(list(strings(archive_rows, "D0", config["D0"])), sizes),
                       "hidden_test": index[arm]["distribution"]}
    write_json(root / "distribution_comparison_v1.1.json", {"test_images": len(ids), "models": output,
                                                           "supplemental_common_holdout": common_holdout})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=("preflight", "infer", "render", "distributions"))
    for name in ("project", "test", "sample", "work", "output", "e0-archive"):
        parser.add_argument("--" + name, type=Path, required=name != "e0-archive")
    parser.add_argument("--commit")
    args = parser.parse_args()
    project, output = args.project.resolve(), args.output.resolve()
    parent = (project / "leaderboard").resolve()
    if (parent.parent != project or not output.is_relative_to(parent) or output == parent
            or output.is_relative_to(lb.REPO) or output == project / "leaderboard/e1-stage2-v1"):
        raise ValueError("Choose an independent private leaderboard run directory")
    # Keep repeatable outputs under a reserved versioned batch-run name.
    if not output.name.startswith("external-stage2-"):
        raise ValueError("Output directory must start with external-stage2-")
    if args.phase == "distributions":
        compare_distributions(output, project, args.sample)
        return
    ids, split, sample = lb.stage2_ids(project, args.sample)
    if args.test.name != lb.TEST_ZIP:
        raise ValueError("Use the original official Stage 2 test ZIP")
    with ZipFile(args.test) as z:
        members = lb.zip_members(z, ids)
        required = args.test.stat().st_size + sum(n.file_size for n in members.values())
    args.work.mkdir(parents=True, exist_ok=True)
    models = BASE_MODELS + (("E0-Rerun",) if args.e0_archive else ())
    with stage("Source checks"):
        policy()
        identity = {"test_zip_sha256": sha256(args.test, show_progress=True), "sample_sha256": sample,
                    "split_manifest_sha256": split, "images": len(ids)}
        if args.phase != "render":
            lb.require_ssd(args.work, required)
        verified = sources(project, models, args.e0_archive, args.work)
        event(f"Official Test inventory: {len(ids)} images; model checkpoints verified: {len(verified)}")
    if args.phase == "infer":
        with run_log(output / "logs"):
            run_inference(args, output, verified, ids, identity)
    if args.phase == "render":
        render(output, ids, identity, models, project, verified)


if __name__ == "__main__":
    main()
