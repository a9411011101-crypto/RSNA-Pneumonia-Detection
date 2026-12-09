"""Export the sole frozen E1 learned-quality operating point from private CPU archives."""

import argparse
import csv
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter
from zipfile import ZipFile

from src import leaderboard as lb
from src.e7_learned_quality import rescore
from src.leaderboard_batch import batches, csv_bytes, strings
from src.progress import work_progress
from src.s1_localization import describe

from .e1_transfer import features_and_scores
from .e1_transfer_holdout import pinned_freeze, verify
from .soft_nms_dual import HERE, RESULTS, apply, frozen, read, sha

NAME = "E7-LearnedQuality-transfer005-stage2.csv"
R1 = "E7-R1-E1-overlap066-stage2.csv"


def transfer_rows(rows, probabilities, weight, policy):
    with work_progress("Frozen Learned Quality and serialization", len(rows), unit="image") as tick:
        for row, scores in zip(rows, probabilities, strict=True):
            boxes = []
            for score, x1, y1, x2, y2 in row["boxes"]:
                if not (0 <= x1 < x2 <= 512 and 0 <= y1 < y2 <= 512):
                    raise ValueError("Invalid E1 512px box")
                boxes.append([score, 2*x1, 2*y1, 2*(x2-x1), 2*(y2-y1)])
            blended = [[s, 0, *xywh] for s, *xywh in rescore(boxes, scores, weight)]
            yield row["patientId"], lb.prediction_string(
                ((box[0], row["boxes"][index][1:]) for index, box in apply(blended, policy)),
                row["size"], policy["final_confidence_strict_gt"])
            tick()


def csv_rows(raw):
    reader = csv.reader(io.StringIO(raw.decode("utf-8"), newline=""))
    if tuple(next(reader, ())) != lb.FIELDS:
        raise ValueError("Invalid submission header")
    return list(reader)


def run(args):
    start = perf_counter()
    if args.output.exists():
        raise FileExistsError(args.output)
    with work_progress("External validation preparation", 6, unit="stage") as stage:
        _, freeze, _, freeze_hash = pinned_freeze()
        plan, arms = frozen()
        if (freeze_hash != "18c7c046ce198c96149b4db570ef2da04950413f5f515a30d1c0e07523d240ed"
                or arms["A"] != freeze["inference"]
                or plan["freeze_sha256"] != freeze["sources"]["baseline_freeze_sha256"]):
            raise ValueError("Frozen Transfer/A/B identity differs")
        pilot = verify(args.pilot, args.train_csv)
        with ZipFile(args.pilot) as archive:
            model = archive.read("quality/full.json")
        if (pilot["zip_sha256"] != freeze["sources"]["pilot_zip_sha256"]
                or sha(model) != freeze["sources"]["model_sha256"]
                or pilot["verdict"] != "GO_TRAIN_ONLY_TRANSFER_PROPOSAL"):
            raise ValueError("Pilot model provenance differs")
        stage()

        public = read(RESULTS / "external/external_evaluation_manifest.json")
        dual = read(HERE / "soft_nms_dual_export_receipt.json")
        r1 = read(HERE.parent / "round1/external-acceptance.json")
        with ZipFile(args.r1) as archive:
            prior = {"R1": archive.read(R1), "A": args.a.read_bytes(), "B": args.b.read_bytes()}
        expected = {"R1": r1["submission"]["submission_csv_sha256"],
                    **{name: dual["candidates"][name]["validation"]["submission_csv_sha256"] for name in ("A", "B")}}
        for name, raw in prior.items():
            if sha(raw) != expected[name]:
                raise ValueError(f"Historical {name} CSV differs")
        ids = [pid for pid, _ in csv_rows(prior["A"])]
        if len(ids) != 3000 or len(set(ids)) != 3000:
            raise ValueError("Invalid reference ID inventory")
        if args.sample and (lb.sha256(args.sample) != public["sample_sha256"] or lb.sample_ids(args.sample) != ids):
            raise ValueError("Official Sample Submission differs")
        stage()

        with TemporaryDirectory(dir=args.output.parent) as folder:
            local = Path(folder)
            with ZipFile(args.archive) as archive:
                members = ["manifest.json", *(f"batch-{i:05d}.json" for i in range(188))]
                if sorted(archive.namelist()) != sorted(f"E1/{name}" for name in members):
                    raise ValueError("Unexpected or duplicate ZIP members")
                with work_progress("Read archive ZIP with CRC checks", len(members), unit="file") as tick:
                    for name in members:
                        (local / name).write_bytes(archive.read(f"E1/{name}"))
                        tick()
            manifest = local / "manifest.json"
            manifest_hash = lb.sha256(manifest)
            if manifest_hash != public["archives"]["E1"]["archive_manifest_sha256"]:
                raise ValueError("E1 archive manifest differs")
            settings = read(manifest)["settings"]
            if any(settings.get(k) != v for k, v in {
                "model": "E1", "candidate_floor": .001, "nms_iou": .70, "max_det": 300, "batch": 16,
                "sample_sha256": public["sample_sha256"], "test_zip_sha256": public["test_zip_sha256"],
                "coordinates": "512x512 XYXY; native width,height stored per image; array order is candidate rank",
                "checkpoint_sha256": freeze["sources"]["checkpoint_sha256"],
            }.items()):
                raise ValueError("E1 archive settings differ")
            rows = batches(local, settings, ids)
            prior["E1"] = csv_bytes(strings(rows, "D0", {"t": .10}))
            if sha(prior["E1"]) != public["csvs"]["E1"]["submission_csv_sha256"]:
                raise ValueError("Historical E1 CSV did not replay exactly")
            stage()
            feature_rows = [{"predictions": [[s, 0, 2*x, 2*y, 2*(u-x), 2*(v-y)]
                              for s, x, y, u, v in row["boxes"]]} for row in rows]
            probabilities, stats = features_and_scores(feature_rows, json.loads(model), pilot["train_only"])
            stage()
            raw = csv_bytes(transfer_rows(rows, probabilities, freeze["weight"], arms["A"]))
            repeat, _ = features_and_scores(feature_rows, json.loads(model), pilot["train_only"])
            if raw != csv_bytes(transfer_rows(rows, repeat, freeze["weight"], arms["A"])):
                raise ValueError("Export is nondeterministic")
            submission = local / NAME
            submission.write_bytes(raw)
            verification = lb.validate(submission, ids, {r["patientId"]: r["size"] for r in rows},
                                       arms["A"]["final_confidence_strict_gt"])
            stage()
            distributions = {}
            for name, payload in {**prior, "Learned Quality": raw}.items():
                records = csv_rows(payload)
                if [pid for pid, _ in records] != ids:
                    raise ValueError(f"ID order differs for {name}")
                scores = [[float(v) for v in value.split()[::5]] for _, value in records]
                if any(group != sorted(group, reverse=True) for group in scores):
                    raise ValueError(f"Confidence rank differs for {name}")
                distributions[name] = {"nonempty_images": sum(bool(group) for group in scores),
                                       "empty_images": sum(not group for group in scores),
                                       "confidence": describe([v for group in scores for v in group])}
        receipt = {"run_id": "e7-learned-quality-transfer005-stage2-v1", "status": "prepared_not_submitted",
                   "file": NAME, "validation": verification, "deterministic_csv": True, "weight": freeze["weight"],
                   "freeze_sha256": freeze_hash, "inference": arms["A"],
                   "archive_zip_sha256": lb.sha256(args.archive), "archive_manifest_sha256": manifest_hash,
                   "archive_batches": 188, "checkpoint_sha256": settings["checkpoint_sha256"],
                   "test_zip_sha256": settings["test_zip_sha256"], "sample_sha256": public["sample_sha256"],
                   "sample_order_evidence": "direct" if args.sample else "accepted Soft-NMS A and exact historical E1",
                   "model_sha256": sha(model), "pilot_zip_sha256": pilot["zip_sha256"],
                   "implementation_sha256": lb.sha256(Path(__file__)),
                   "historical_csv_sha256": {name: sha(payload) for name, payload in prior.items()},
                   "test_candidates": stats["e1_candidates"], "distributions": distributions,
                   "wall_seconds": perf_counter()-start}
        args.output.mkdir(exist_ok=False)
        (args.output / NAME).write_bytes(raw)
        (args.output / "export-receipt.json").write_text(json.dumps(receipt, indent=2)+"\n", encoding="utf-8")
        stage()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("archive", "pilot", "train-csv", "r1", "a", "b", "output"):
        parser.add_argument("--"+name, type=Path, required=True)
    parser.add_argument("--sample", type=Path)
    run(parser.parse_args())
