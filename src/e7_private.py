"""Run the frozen candidate or E4-H complement check against existing Drive artifacts."""
import argparse
from pathlib import Path

from . import leaderboard as lb
from .analysis import publish_receipt, read_json, read_predictions, verified_receipt
from .dataset import atomic_output, sha256, write_json
from .e1 import REPO
from .e7_confirm import verify_freeze
from .e7_round1 import apply_rule
from .e5_holdout import diagnose
from .leaderboard_audit import load_reference
from .leaderboard_batch import E1_CSV_SHA, batches, csv_bytes, strings
from .s2_scaling import SIZES, evaluate, size_index, split_rows


def xywh(b):
    s, x1, y1, x2, y2 = b
    return [s, 0, x1, y1, x2-x1, y2-y1]


def hidden_rows(rows, config):
    if config["rescue"] is not None:
        raise ValueError("Only classifier-free frozen suppression is deployable by this export")
    for row in rows:
        saved = row["boxes"]
        keep = apply_rule([xywh(box) for box in saved], 0, config)
        indexes = {i for i, _ in keep}
        # Keep serialization order and unmodified floating source coordinates.
        yield from strings([{**row, "boxes": [box for i, box in enumerate(saved) if i in indexes]}],
                           "D0", {"t": .10})


def export(project, receipts, out):
    freeze, _ = verify_freeze(receipts)
    if not verified_receipt(receipts, "holdout-manifest.json", required=["freeze.json", "holdout.json"]):
        raise ValueError("Frozen Holdout receipt is missing or changed")
    holdout = read_json(receipts / "holdout.json")
    if (not holdout["holdout"]["go"] or holdout["freeze_sha256"] != sha256(receipts / "freeze.json")
            or holdout["holdout"]["grade"] != "A"):
        raise ValueError("Frozen model did not pass its internal operating constraint")
    public = read_json(REPO / "results/external/external_evaluation_manifest.json")
    reference = public["archives"]["E1"]
    folder = project / "leaderboard/external-stage2-v1/archives/E1"
    manifest = folder / "manifest.json"
    sample = project / "leaderboard/input" / lb.SAMPLE
    ids = lb.sample_ids(sample)
    if (len(ids) != 3000 or sha256(sample) != public["sample_sha256"]
            or sha256(manifest) != reference["archive_manifest_sha256"]):
        raise ValueError("Expected original Stage 2 sample and E1 Test archive")
    settings = read_json(manifest)["settings"]
    if (settings["checkpoint_sha256"] != freeze["protocol"]["sources"]["e1_checkpoint_sha256"]
            or settings["sample_sha256"] != public["sample_sha256"]):
        raise ValueError("Hidden Test checkpoint or sample differs from verified sources")
    rows = batches(folder, settings, ids)
    base = csv_bytes(strings(rows, "D0", {"t": .10}))
    import hashlib
    if hashlib.sha256(base).hexdigest() != E1_CSV_SHA:
        raise ValueError("Baseline Test CSV failed byte-for-byte replay")
    data = csv_bytes(hidden_rows(rows, freeze["policy"]))
    candidate_hash = hashlib.sha256(data).hexdigest()
    if candidate_hash in {entry["submission_csv_sha256"] for entry in public["csvs"].values()}:
        raise ValueError("Candidate equals a previously submitted CSV")
    path = out / "E7-R1-E1-overlap066-stage2.csv"
    size = {r["patientId"]: r["size"] for r in rows}
    provenance = {"policy": freeze["policy"], "freeze_sha256": holdout["freeze_sha256"],
                  "hidden_archive_manifest_sha256": reference["archive_manifest_sha256"],
                  "model_checkpoint_sha256": settings["checkpoint_sha256"], "validation": "grade A",
                  "baseline_submission_sha256": E1_CSV_SHA, "sample_sha256": public["sample_sha256"]}
    if path.exists():
        if not verified_receipt(out, "manifest.json", provenance, [path.name]):
            raise ValueError("Existing candidate receipt differs")
        return lb.validate(path, ids, size)
    with atomic_output(path) as pending:
        pending.write_bytes(data)
        checked = lb.validate(pending, ids, size)
    publish_receipt(out, "manifest.json", [path], provenance)
    return checked


def complement(project, archive, upper, split, out):
    all_rows, checkpoint = load_reference(None, archive, upper)
    cal, _ = split_rows(all_rows, split, upper, checkpoint)
    public = read_json(REPO / "results/external/prediction_distributions.json")
    digest = public["supplemental_common_holdout"]["E4-H"]["predictions_sha256"]
    evaluation = project / "E4/training/formal-e4-v1/evaluation"
    folder = evaluation / "E4-H"
    protocol_path = evaluation / "protocol.json"
    predictions = folder / "predictions.jsonl"
    if (sha256(protocol_path) != lb.E4_PROTOCOL_SHA or sha256(predictions) != digest
            or not verified_receipt(folder, "predictions_manifest.json",
                                    {"evaluation": read_json(protocol_path), "arm": "E4-H"},
                                    [predictions.name])):
        raise ValueError("Original E4-H Validation prediction sources differ")
    expected = [r["patientId"] for r in all_rows]
    e4 = read_predictions(predictions, expected)
    if any((a["gt"], a["group"]) != (b["gt"], b["group"]) for a, b in zip(all_rows, e4, strict=True)):
        raise ValueError("E4-H and E1 GT or groups differ")
    cuts = read_json(REPO / "results/S1/summary.json")["gt_area_tertile_cutoffs_px2"]
    hard = {r["patientId"]: r for r in e4}
    bins = {s: dict(both_hit=0, e1_only=0, hard_only=0, both_miss=0) for s in SIZES}
    by_model = {model: {"background_fp": 0, "duplicates": 0} for model in ("E1", "E4-H")}
    for row in cal:
        gt = row["gt"]
        hits = []
        for model, r in (("E1", row), ("E4-H", hard[row["patientId"]])):
            match, fp, duplicate, _ = diagnose(
                [(i, b) for i, b in enumerate(r["predictions"]) if b[0] > .10], gt)
            hits.append(match)
            by_model[model]["duplicates"] += len(duplicate)
            by_model[model]["background_fp"] += len(fp) if not gt else 0
        for g, box in enumerate(gt):
            event = (("both_miss", "hard_only"), ("e1_only", "both_hit"))[g in hits[0]][g in hits[1]]
            bins[SIZES[size_index(box, cuts)]][event] += 1
    result = {"partition": "calibration", "n": len(cal), "e4_predictions_sha256": digest,
              "e3_split_sha256": sha256(split), "agreement_by_gt_size": bins, "errors": by_model,
              "e4_calibration_metrics": evaluate([hard[r["patientId"]] for r in cal], cuts)[0]}
    if out.exists() and read_json(out) != result:
        raise FileExistsError("Existing complement summary differs")
    write_json(out, result)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    phases = parser.add_subparsers(dest="phase", required=True)
    for name, flags in (("export", ("project", "receipts", "out")),
                        ("complement", ("project", "archive", "upper", "split", "out"))):
        sub = phases.add_parser(name)
        for flag in flags:
            sub.add_argument("--" + flag, type=Path, required=True)
    params = vars(parser.parse_args())
    phase = params.pop("phase")
    print((export if phase == "export" else complement)(**params))
