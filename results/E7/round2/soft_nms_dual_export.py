"""Render both frozen Soft-NMS CSVs from complete External Evaluation batches."""

import argparse
import json
import math
from pathlib import Path
from tempfile import TemporaryDirectory

from src import leaderboard as lb
from src.leaderboard_batch import batches, csv_bytes, strings

from .soft_nms_dual import RESULTS, apply, frozen, read, sha


def predictions(rows, config):
    threshold = config["final_confidence_strict_gt"]
    for row in rows:
        xyxy = [box[1:] for box in row["boxes"]]
        boxes = []
        for box, (x1,y1,x2,y2) in zip(row["boxes"], xyxy, strict=True):
            if not (all(map(math.isfinite, box)) and 0 <= x1 < x2 <= 512 and 0 <= y1 < y2 <= 512):
                raise ValueError("Invalid 512px archive box")
            boxes.append([box[0], 0, x1, y1, x2-x1, y2-y1])
        ranked = apply(boxes, config)
        yield row["patientId"], lb.prediction_string(
            ((box[0], xyxy[index]) for index,box in ranked), row["size"], threshold)


def export(archive, sample, output):
    plan, configs = frozen()
    published = read(RESULTS / "external/external_evaluation_manifest.json")
    manifest = archive / "manifest.json"
    if sha(manifest.read_bytes()) != published["archives"]["E1"]["archive_manifest_sha256"]:
        raise ValueError("Archive manifest differs from accepted External Evaluation")
    if sha(sample.read_bytes()) != published["sample_sha256"]:
        raise ValueError("Official Stage 2 Sample Submission SHA-256 differs")
    ids = lb.sample_ids(sample)
    settings = read(manifest)["settings"]
    if len(ids) != 3000 or any(settings.get(k) != v for k,v in {
            "model":"E1", "candidate_floor":.001, "nms_iou":.70, "max_det":300,
            "sample_sha256":published["sample_sha256"], "test_zip_sha256":published["test_zip_sha256"],
            "coordinates":"512x512 XYXY; native width,height stored per image; array order is candidate rank",
            "checkpoint_sha256":published["archives"]["E1"]["checkpoint_sha256"]}.items()):
        raise ValueError("External archive setting differs")
    rows = batches(archive, settings, ids)
    baseline = csv_bytes(strings(rows, "D0", {"t":.10}))
    if sha(baseline) != published["csvs"]["E1"]["submission_csv_sha256"]:
        raise ValueError("Archive cannot reconstruct the historical E1 submission")
    sizes = {row["patientId"]:row["size"] for row in rows}
    if output.exists():
        raise FileExistsError("Choose an unused private output directory")
    with TemporaryDirectory() as tmp:
        files = {}
        receipts = {}
        for name, config in configs.items():
            threshold = config["final_confidence_strict_gt"]
            filename = f"E7-R2-E1-LinearSoftNMS-final{round(threshold*1000):04d}-stage2.csv"
            payload = csv_bytes(predictions(rows, config))
            if payload != csv_bytes(predictions(rows, config)):
                raise ValueError("Frozen CSV is nondeterministic")
            path = Path(tmp) / filename
            path.write_bytes(payload)
            receipt = lb.validate(path, ids, sizes, threshold)
            for _, text in lb.table(path):
                scores = [float(v) for v in text.split()[::5]]
                if scores != sorted(scores, reverse=True):
                    raise ValueError("PredictionString rank differs")
            files[filename] = payload
            receipts[name] = {"file":filename,"validation":receipt,"freeze_sha256":plan["freeze_sha256"][name],
                              "inference":config}
        output.mkdir(parents=True)
        for filename,payload in files.items():
            with (output / filename).open("xb") as stream:
                stream.write(payload)
        with (output / "manifest.json").open("x", encoding="utf-8") as stream:
            json.dump({"run_id":"e7-r2-soft-nms-dual-stage2-v1","candidates":receipts,
                       "sources": {"archive_manifest_sha256":sha(manifest.read_bytes()),
                                   "sample_sha256":published["sample_sha256"],
                                   "checkpoint_sha256": settings["checkpoint_sha256"],
                                   "test_zip_sha256": settings["test_zip_sha256"],
                                   "baseline_csv_sha256":sha(baseline)},
                       "implementation_sha256":{p.name:sha(p.read_bytes()) for p in
                          (Path(__file__), Path(__file__).with_name("soft_nms_dual.py"))}}, stream, indent=2)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("archive","sample","output"):
        parser.add_argument("--"+name, required=True, type=Path)
    args = parser.parse_args()
    export(args.archive, args.sample, args.output)


if __name__ == "__main__":
    main()
