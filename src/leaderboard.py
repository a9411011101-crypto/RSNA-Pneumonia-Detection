"""Offline RSNA Stage 2 submission preparation. No Kaggle network operations."""
import argparse
import csv
import hashlib
import json
import math
import platform
import re
import shutil
import subprocess
from contextlib import contextmanager
from datetime import date, datetime, timezone
from importlib.metadata import version
from pathlib import Path, PurePosixPath
from tempfile import TemporaryDirectory
from zipfile import BadZipFile, ZipFile

from .analysis import publish_receipt, read_json, verified_receipt
from .dataset import copy_progress, require_ssd, sha256
from .e1 import REPO, layout, verified_split

FIELDS = ("patientId", "PredictionString")
TEST_ZIP = "stage_2_test_images.zip"
SAMPLE = "stage_2_sample_submission.csv"
BASE_CONFIDENCE = .10
CANDIDATE_FLOOR = .001
MAX_DET = 300
IMAGE_SIZE = 512
E4_PROTOCOL_SHA = "1419b75dc46f7f034dc77225f592b2314933c4926f50acffebe0b55697f94479"


def table(path):
    with path.open(newline="", encoding="utf-8-sig") as stream:
        reader = csv.reader(stream, strict=True)
        if tuple(next(reader, ())) != FIELDS:
            raise ValueError("Expected Stage 2 patientId,PredictionString columns")
        rows = list(reader)
    if not rows or any(len(row) != 2 or not re.fullmatch(r"[A-Za-z0-9-]+", row[0]) for row in rows):
        raise ValueError("Invalid Stage 2 CSV rows")
    if len({row[0] for row in rows}) != len(rows):
        raise ValueError("Repeated patientId in CSV")
    return rows


def sample_ids(sample):
    if sample.name != SAMPLE:
        raise ValueError(f"Provide the official {SAMPLE}")
    return [pid for pid, _ in table(sample)]


def stage2_ids(project, sample):
    digest = sha256(sample)
    ids = sample_ids(sample)
    if sha256(sample) != digest:
        raise ValueError("Sample CSV changed while reading")
    _, split = layout(project)
    groups, _ = verified_split(split, read_json(REPO / "configs/E0.json")["rerun"])
    if set(ids) & (groups["train"] | groups["val"]):
        raise ValueError("Sample submission overlaps the frozen Stage 2 training/Validation population")
    return ids, sha256(split / "manifest.json"), digest


def checkpoint_source(project, model, override=None):
    if model in {"E4-R", "E4-H"}:
        root = project / "E4/training/formal-e4-v1"
        proof = root / "evaluation/protocol.json"
        if sha256(proof) != E4_PROTOCOL_SHA:
            raise ValueError("E4 Evaluation Protocol differs from the archived formal receipt")
        expected = read_json(proof)["checkpoints"][model]
        path = root / model / "epoch-5.pt"
        run_id = root.name
    else:
        proof = REPO / "results" / model / "report-manifest.json"
        report = read_json(proof)
        hashes = report.get("checkpoint_sha256") or report["local_audit"]["checkpoint_sha256"]
        expected = hashes["weights/best.pt"]
        run_id = report["run_id"]
        path = project / model / "runs" / run_id / "weights/best.pt"
    path = override or path
    if sha256(path) != expected:
        raise ValueError(f"{model} checkpoint SHA-256 differs from the formal source")
    return path, {"model": model, "run_id": run_id, "checkpoint_sha256": expected,
                  "checkpoint_source_receipt_sha256": sha256(proof)}


@contextmanager
def dicoms(source, ids, work):
    """Copy a verified inventory to SSD without extracting arbitrary paths."""
    with TemporaryDirectory(prefix="rsna-stage2-", dir=work) as temporary:
        local = Path(temporary)
        images = local / "dicom"
        images.mkdir()
        if source.is_dir():
            files = directory_members(source, ids)
            require_ssd(local, sum(p.stat().st_size for p in files))
            from tqdm import tqdm
            for path in tqdm(files, desc="Stage test DICOMs", unit="image"):
                shutil.copyfile(path, images / path.name)
            identity = hashlib.sha256()
            for pid in ids:
                identity.update(f"{pid}:{sha256(images / (pid + '.dcm'))}\n".encode())
            receipt = {"test_directory_sha256": identity.hexdigest()}
        else:
            if source.name != TEST_ZIP:
                raise ValueError(f"Provide the official {TEST_ZIP}")
            with ZipFile(source) as archive:
                files = zip_members(archive, ids)
                require_ssd(local, source.stat().st_size + sum(p.file_size for p in files.values()))
            staged = local / TEST_ZIP
            copy_progress(source, staged, "Stage test ZIP")
            receipt = {"test_zip_sha256": sha256(staged)}
            with ZipFile(staged) as archive:
                files = zip_members(archive, ids)
                from tqdm import tqdm
                for pid in tqdm(ids, desc="Extract test DICOMs", unit="image"):
                    with archive.open(files[pid]) as reader, (images / f"{pid}.dcm").open("xb") as writer:
                        shutil.copyfileobj(reader, writer)
        yield images, receipt


def check_members(actual, ids):
    if actual != set(ids):
        raise ValueError(f"Test inventory differs from sample: {len(set(ids)-actual)} missing, "
                         f"{len(actual-set(ids))} extra")


def directory_members(source, ids):
    if source.name != "stage_2_test_images":
        raise ValueError("Use the official Stage 2 test directory")
    files = list(source.iterdir())
    if any(not p.is_file() or p.is_symlink() or p.suffix != ".dcm" for p in files):
        raise ValueError("Unexpected member in Stage 2 test directory")
    check_members({p.stem for p in files}, ids)
    return files


def zip_members(archive, ids):
    files = {}
    for entry in archive.infolist():
        if entry.is_dir():
            if entry.filename != "stage_2_test_images/":
                raise ValueError("Unexpected Stage 2 ZIP directory")
            continue
        path = PurePosixPath(entry.filename)
        if (entry.filename not in {path.name, f"stage_2_test_images/{path.name}"}
                or path.suffix != ".dcm" or "\\" in entry.filename or path.stem in files):
            raise ValueError("Invalid or repeated ZIP member")
        files[path.stem] = entry
    check_members(set(files), ids)
    return files


def dicom_dimensions(path):
    from pydicom import dcmread
    from pydicom.errors import InvalidDicomError
    try:
        data = dcmread(path, stop_before_pixels=True)
    except InvalidDicomError as error:
        raise ValueError("Invalid Stage 2 DICOM header") from error
    width, height = int(data.Columns), int(data.Rows)
    if min(width, height) <= 0 or int(getattr(data, "NumberOfFrames", 1)) != 1:
        raise ValueError("Unexpected DICOM dimensions or frame count")
    return width, height


def prepare_image(path, size):
    from PIL import Image
    from pydicom import dcmread
    pixels = dcmread(path).pixel_array
    if pixels.shape != (size[1], size[0]) or pixels.dtype.name != "uint8":
        raise ValueError("Expected native grayscale uint8 Stage 2 pixels")
    # The formal cache uses native pixels, PIL bilinear resize, then PNG decoded as BGR.
    import numpy as np
    gray = np.asarray(Image.fromarray(pixels).resize((IMAGE_SIZE, IMAGE_SIZE), Image.Resampling.BILINEAR))
    return np.repeat(gray[:, :, None], 3, axis=2)


def prediction_string(boxes, size, confidence):
    width, height = size
    result = []
    for score, xyxy in boxes:
        if not math.isfinite(score) or not confidence < score <= 1 or not all(map(math.isfinite, xyxy)):
            continue
        x1, y1, x2, y2 = xyxy
        x1, x2 = (min(width, max(0, v * width / IMAGE_SIZE)) for v in (x1, x2))
        y1, y2 = (min(height, max(0, v * height / IMAGE_SIZE)) for v in (y1, y2))
        if x2 <= x1 or y2 <= y1:
            continue
        x, y = math.floor(x1), math.floor(y1)
        result.append(f"{score!r} {x} {y} {math.ceil(x2)-x} {math.ceil(y2)-y}")
    return " ".join(result)


def validate(path, ids, sizes, confidence=BASE_CONFIDENCE):
    import pandas as pd
    rows = table(path)
    if [pid for pid, _ in rows] != ids:
        raise ValueError("Submission patientId membership or sample order differs")
    boxes = empty = 0
    for pid, value in rows:
        tokens = value.split()
        if value != " ".join(tokens) or len(tokens) % 5 or len(tokens) // 5 > MAX_DET:
            raise ValueError("Invalid PredictionString spacing or box count")
        empty += not tokens
        boxes += len(tokens) // 5
        width, height = sizes[pid]
        for i in range(0, len(tokens), 5):
            score, x, y, w, h = map(float, tokens[i:i+5])
            if (not math.isfinite(score) or not confidence < score <= 1
                    or not all(v.is_integer() for v in (x, y, w, h))
                    or not (0 <= x < x+w <= width and 0 <= y < y+h <= height)):
                raise ValueError("Invalid or out-of-range confidence or bounding box")
    parsed = pd.read_csv(path, dtype=str, keep_default_na=False)
    if tuple(parsed.columns) != FIELDS or list(parsed.itertuples(index=False, name=None)) != [tuple(r) for r in rows]:
        raise ValueError("Submission does not round-trip through pandas")
    size = path.stat().st_size
    if not len(ids) < size <= 64 + sum(len(p.encode("utf-8"))+4 for p in ids) + boxes*160:
        raise ValueError("Unexpected submission byte size")
    return {"rows": len(rows), "boxes": boxes, "empty_rows": empty, "bytes": size,
            "submission_csv_sha256": sha256(path)}


def revision(asserted):
    try:
        git_commit = subprocess.check_output(["git", "-C", str(REPO), "rev-parse", "HEAD"],
                                             text=True, stderr=subprocess.DEVNULL).strip()
    except (OSError, subprocess.CalledProcessError):
        git_commit = None
    commit = asserted or git_commit
    if not commit or not re.fullmatch(r"[0-9a-f]{40}", commit) or git_commit and commit != git_commit:
        raise ValueError("Provide the full source base SHA when running from a ZIP")
    return {"git_commit_sha": commit, "git_sha_verified_locally": bool(git_commit),
            "source_sha256": {name: sha256(REPO / name) for name in (
                "src/leaderboard.py", "src/dataset.py", "src/e1.py", "src/e4_train.py", "requirements.txt")}}


def detector_for(model, weight, project):
    import torch
    from ultralytics import YOLO
    if model not in {"E4-R", "E4-H"}:
        return YOLO(str(weight))
    from .e4_train import load
    folder = project / "E4/training/formal-e4-v1" / model
    if weight.resolve() != (folder / "epoch-5.pt").resolve():
        raise ValueError(f"{model} requires the formal epoch-5 checkpoint next to its private receipt")
    protocol = read_json(folder / "protocol.json")
    if (protocol.get("run_id"), protocol.get("arm"), protocol.get("formal")) != ("formal-e4-v1", model, True):
        raise ValueError("Invalid formal E4-H training protocol")
    state = load(folder, "epoch-5", protocol)
    if state["updates"] != 1280:
        raise ValueError("E4-H checkpoint is not the final 1,280-update model")
    initial, _ = checkpoint_source(project, "E1")
    detector = YOLO(str(initial))
    detector.model.float().load_state_dict(state["model"], strict=True)
    detector.model.eval()
    if not torch.cuda.is_available():
        raise RuntimeError("CUDA is required for the formal inference recipe")
    return detector


def private_output(path, project):
    root = (project / "leaderboard").resolve()
    if (root.parent != project or not path.is_relative_to(root) or path == root
            or path.is_relative_to(REPO) or path.exists()):
        raise ValueError("Use a new output directory under the private project leaderboard folder")


def generate(args, ids, split_sha, sample_sha, weight, model):
    import torch
    from .e1 import verify_evaluation_runtime
    from tqdm import tqdm
    private_output(args.output, args.project)
    revision_info = revision(args.commit)
    verify_evaluation_runtime()
    detector = detector_for(args.model, weight, args.project)
    with dicoms(args.test, ids, args.work) as (images, source):
        sizes = {pid: dicom_dimensions(images / f"{pid}.dcm") for pid in ids}
        with TemporaryDirectory(dir=args.work) as temp:
            csv_path = Path(temp) / "submission.csv"
            with csv_path.open("w", newline="", encoding="utf-8") as stream:
                writer = csv.writer(stream)
                writer.writerow(FIELDS)
                with tqdm(total=len(ids), desc="Official Stage 2 inference", unit="image") as progress:
                    for start in range(0, len(ids), args.batch):
                        batch = ids[start:start+args.batch]
                        images_batch = [prepare_image(images / f"{pid}.dcm", sizes[pid]) for pid in batch]
                        preds = detector.predict(images_batch, imgsz=IMAGE_SIZE, conf=CANDIDATE_FLOOR,
                                                 iou=args.nms, max_det=MAX_DET, batch=args.batch, device=0,
                                                 verbose=False)
                        for pid, prediction in zip(batch, preds, strict=True):
                            if prediction.orig_shape != (IMAGE_SIZE, IMAGE_SIZE):
                                raise ValueError("Detector returned an unexpected coordinate frame")
                            boxes = zip(prediction.boxes.conf.cpu().tolist(),
                                        prediction.boxes.xyxy.cpu().tolist(), strict=True)
                            writer.writerow((pid, prediction_string(boxes, sizes[pid], args.confidence)))
                        progress.update(len(batch))
            checks = validate(csv_path, ids, sizes, args.confidence)
            if sha256(args.sample) != sample_sha or sha256(weight) != model["checkpoint_sha256"]:
                raise ValueError("Sample CSV or checkpoint changed during inference")
            args.output.mkdir(parents=True, exist_ok=False)
            final = args.output / csv_path.name
            shutil.copyfile(csv_path, final)
            if sha256(final) != checks["submission_csv_sha256"]:
                raise OSError("Drive copy hash differs")
            settings = {**model, **revision_info, **source, "status": "CSV_VALIDATED",
                        "sample_sha256": sample_sha, "fixed_split_manifest_sha256": split_sha,
                        "confidence_strictly_above": args.confidence, "nms_iou": args.nms,
                        "nms_candidate_floor": CANDIDATE_FLOOR, "max_det": MAX_DET,
                        "image_size": IMAGE_SIZE, "batch": args.batch,
                        "preprocessing": "native grayscale uint8, Pillow bilinear, three repeated channels",
                        "coordinates": "native pixel XYWH, outward integer rounding after clipping",
                        "runtime": {"python": platform.python_version(), "cuda": torch.version.cuda,
                                    "gpu": torch.cuda.get_device_name(0), **{name: version(name) for name in
                                    ("torch", "torchvision", "numpy", "ultralytics", "Pillow", "pydicom")}},
                        "validation": checks}
            publish_receipt(args.output, "manifest.json", [final], settings)
            if not verified_receipt(args.output, "manifest.json", settings, ["submission.csv"]):
                raise OSError("Could not verify the private submission receipt")
            return checks


def record(args):
    folder = args.output
    root = (args.project / "leaderboard").resolve()
    if not folder.is_relative_to(root) or root.parent != args.project or folder.is_relative_to(REPO):
        raise ValueError("Recording requires a private leaderboard output")
    if not verified_receipt(folder, "manifest.json", required=["submission.csv"]):
        raise ValueError("Submission receipt failed verification")
    settings = read_json(folder / "manifest.json")["settings"]
    if settings["status"] != "CSV_VALIDATED" or sha256(folder / "submission.csv") != settings["validation"]["submission_csv_sha256"]:
        raise ValueError("Submission CSV provenance mismatch")
    scores = (args.public_score, args.private_score)
    if any(value is not None and not 0 <= value <= 1 for value in scores):
        raise ValueError("Leaderboard score must lie between 0 and 1")
    if args.status == "scored" and all(value is None for value in scores) or args.status != "scored" and any(
            value is not None for value in scores):
        raise ValueError("Use scored status only with an observed score")
    timestamp = datetime.now(timezone.utc)
    summary = {key: settings[key] for key in ("model", "run_id", "checkpoint_sha256",
                                              "git_commit_sha", "confidence_strictly_above", "nms_iou")}
    summary.update(submission_csv_sha256=settings["validation"]["submission_csv_sha256"],
                   submission_date=args.date.isoformat(), kaggle_submission_id=args.submission_id,
                   kaggle_public_score=args.public_score, kaggle_private_score=args.private_score,
                   status=args.status)
    ledger = folder / "tracking"
    ledger.mkdir(exist_ok=True)
    with (ledger / f"{timestamp:%Y%m%dT%H%M%S%fZ}.json").open("x", encoding="utf-8") as stream:
        json.dump({**summary, "notes": args.notes, "submission_manifest_sha256": sha256(folder / "manifest.json")},
                  stream, indent=2, ensure_ascii=False)
    return summary


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    commands = cli.add_subparsers(dest="action", required=True)
    for action in ("preflight", "generate", "validate", "record"):
        cmd = commands.add_parser(action)
        cmd.add_argument("--project", type=lambda p: Path(p).resolve(), required=True)
        if action in {"generate", "record"}:
            cmd.add_argument("--output", type=lambda p: Path(p).resolve(), required=True)
        if action == "record":
            cmd.add_argument("--submission-id", required=True, type=int)
            cmd.add_argument("--date", required=True, type=date.fromisoformat)
            cmd.add_argument("--status", required=True, choices=("submitted", "scored", "rejected"))
            cmd.add_argument("--public-score", type=float)
            cmd.add_argument("--private-score", type=float)
            cmd.add_argument("--notes", default="")
            continue
        cmd.add_argument("--test", required=True, type=Path)
        cmd.add_argument("--sample", required=True, type=Path)
        cmd.add_argument("--work", type=Path, default=Path("/content"))
        cmd.add_argument("--confidence", type=float, default=BASE_CONFIDENCE)
        if action == "validate":
            cmd.add_argument("--csv", type=Path, required=True)
            continue
        cmd.add_argument("--model", choices=("E1", "E2", "E4-H"), default="E1")
        cmd.add_argument("--checkpoint", type=Path)
        cmd.add_argument("--nms", type=float, default=.70)
        cmd.add_argument("--batch", type=int, default=16)
        cmd.add_argument("--commit", help="Full Git base SHA for a source ZIP")
    args = cli.parse_args()
    try:
        if args.action == "record":
            if args.submission_id <= 0:
                raise ValueError("Use the actual positive Kaggle submission ID")
            result = record(args)
        else:
            if not CANDIDATE_FLOOR <= args.confidence < 1:
                raise ValueError("Invalid strict confidence threshold")
            ids, split_sha, sample_sha = stage2_ids(args.project, args.sample)
            if args.action == "validate":
                with dicoms(args.test, ids, args.work) as (images, _):
                    sizes = {pid: dicom_dimensions(images / f"{pid}.dcm") for pid in ids}
                    result = validate(args.csv, ids, sizes, args.confidence)
            else:
                if not 0 < args.nms <= 1 or args.batch < 1:
                    raise ValueError("Invalid NMS IoU or batch size")
                weight, model = checkpoint_source(args.project, args.model, args.checkpoint)
                if args.action == "generate":
                    result = generate(args, ids, split_sha, sample_sha, weight, model)
                else:
                    if args.test.is_dir():
                        directory_members(args.test, ids)
                    else:
                        if args.test.name != TEST_ZIP:
                            raise ValueError(f"Provide the official {TEST_ZIP}")
                        with ZipFile(args.test) as archive:
                            zip_members(archive, ids)
                    result = {**model, "rows": len(ids), "sample_sha256": sample_sha,
                              "confidence_strictly_above": args.confidence, "nms_iou": args.nms,
                              "test_inventory": "matched", "status": "INPUT_PREFLIGHT_COMPLETE"}
        print(json.dumps(result, indent=2, ensure_ascii=False))
    except (OSError, KeyError, AttributeError, ValueError, RuntimeError, BadZipFile, csv.Error) as error:
        cli.exit(1, f"Stage 2 submission stopped: {error}\n")


if __name__ == "__main__":
    main()
