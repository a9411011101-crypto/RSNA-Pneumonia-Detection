"""Read-only E1 submission inventory and label-free distribution comparison."""
import argparse
import json
import math
from collections import Counter
from pathlib import Path
from zipfile import BadZipFile, ZipFile

from .analysis import read_json
from .dataset import sha256
from .leaderboard import (BASE_CONFIDENCE, TEST_ZIP, checkpoint_source, dicom_dimensions,
                          prediction_string, stage2_ids, table, validate, zip_members)
from .leaderboard_audit import load_reference, native_boxes, submission_receipt

QUANTILES = (.05, .25, .50, .75, .95)
SMALL_AREA = .0001


def quantiles(values):
    ordered = sorted(values)
    result = {}
    for q in QUANTILES:
        if ordered:
            position = q * (len(ordered)-1)
            lower, upper = math.floor(position), math.ceil(position)
            value = ordered[lower] + (ordered[upper]-ordered[lower]) * (position-lower)
        else:
            value = None
        result[f"p{int(100*q):02}"] = value
    return result


def distribution(rows, sizes):
    dimensions = Counter()
    per_image, confidence, area, ratio, cx, cy = [], [], [], [], [], []
    edge = tiny = 0
    for pid, text in rows:
        width, height = sizes[pid]
        dimensions[f"{width}x{height}"] += 1
        tokens = text.split()
        per_image.append(len(tokens)//5)
        for i in range(0, len(tokens), 5):
            score, x, y, w, h = map(float, tokens[i:i+5])
            confidence.append(score)
            area.append(w*h/(width*height))
            ratio.append(w/h)
            cx.append((x+w/2)/width)
            cy.append((y+h/2)/height)
            edge += x == 0 or y == 0 or x+w == width or y+h == height
            tiny += area[-1] < SMALL_AREA
    total, boxes = len(rows), len(area)
    positive = sum(n > 0 for n in per_image)
    return {"images": total, "dimensions": dict(dimensions), "images_with_boxes": positive,
            "images_without_boxes": total-positive, "fraction_with_boxes": positive/total,
            "fraction_without_boxes": (total-positive)/total, "boxes": boxes, "boxes_per_image": boxes/total,
            "confidence": quantiles(confidence), "area_fraction": quantiles(area),
            "width_to_height": quantiles(ratio), "normalized_center_x": quantiles(cx),
            "normalized_center_y": quantiles(cy),
            "tiny_boxes": tiny, "tiny_box_fraction": tiny/boxes if boxes else None,
            "boundary_boxes": edge, "boundary_box_fraction": edge/boxes if boxes else None}


def test_dimensions(archive, ids):
    if archive.name != TEST_ZIP:
        raise ValueError(f"Expected original {TEST_ZIP}")
    with ZipFile(archive) as source:
        members = zip_members(source, ids)
        sizes = {}
        # Iterate in physical archive order. pydicom reads metadata before PixelData.
        for pid, member in sorted(members.items(), key=lambda item: item[1].header_offset):
            with source.open(member) as stream:
                sizes[pid] = dicom_dimensions(stream)
    return sizes


def audit(project, archive, sample, submission, verify_zip):
    validation, best = load_reference(project, None, None)
    checks = submission_receipt(submission, best)
    _, checkpoint = checkpoint_source(project, "E1")
    ids, split_sha, sample_sha = stage2_ids(project, sample)
    saved = read_json(submission / "manifest.json")["settings"]
    if (sample_sha != saved["sample_sha256"] or split_sha != saved["fixed_split_manifest_sha256"]
            or checkpoint["checkpoint_sha256"] != best):
        raise ValueError("Sample, fixed split or checkpoint differs from submission provenance")
    digest = None
    if verify_zip:
        digest = sha256(archive, show_progress=True)
        if not saved.get("test_zip_sha256") or digest != saved["test_zip_sha256"]:
            raise ValueError("Test archive SHA-256 differs from submission provenance")
    sizes = test_dimensions(archive, ids)
    submission_path = submission / "submission.csv"
    verified_csv = validate(submission_path, ids, sizes)
    hidden_rows = table(submission_path)
    if verified_csv["submission_csv_sha256"] != checks["csv_sha256"]:
        raise ValueError("CSV changed since receipt verification")
    if sha256(submission_path) != verified_csv["submission_csv_sha256"]:
        raise ValueError("CSV changed while preparing distribution statistics")
    val_sizes = (1024, 1024)
    val_rows = [(row["patientId"], prediction_string(native_boxes(row["predictions"]),
                                                     val_sizes, BASE_CONFIDENCE)) for row in validation]
    return {"status": "ZIP_AND_CSV_VERIFIED" if verify_zip else "INVENTORY_AND_CSV_VERIFIED",
            "scope": "Existing artifacts only; no inference, pixel validation or Kaggle score verification",
            "provenance": {**checks, "checkpoint_sha256": best, "sample_sha256": sample_sha,
                           "split_manifest_sha256": split_sha, "test_zip_sha256_verified": digest,
                           "submission_manifest_sha256": sha256(submission / "manifest.json"),
                           "checkpoint_source_receipt_sha256": checkpoint["checkpoint_source_receipt_sha256"],
                           "submission_source_sha256": saved["source_sha256"]["src/leaderboard.py"]},
            "checks": {"test_dicom_members": len(sizes), "unique_test_ids": len(sizes),
                       "sample_unique_ids": len(ids), "csv_unique_ids": verified_csv["rows"],
                       "missing_ids": 0, "extra_ids": 0, "duplicate_ids": 0,
                       "test_id_overlap_with_fixed_split": 0, "invalid_boxes": 0},
            "method": {"confidence_strictly_above": BASE_CONFIDENCE, "nms_iou_as_recorded": saved["nms_iou"],
                       "candidate_floor_as_recorded": saved["nms_candidate_floor"],
                       "max_det_as_recorded": saved["max_det"], "image_size_as_recorded": saved["image_size"],
                       "batch_as_recorded": saved["batch"], "preprocessing_as_recorded": saved["preprocessing"],
                       "box_space": "Integer native-pixel XYWH on both datasets",
                       "quantile_method": "Linear interpolation over sorted boxes",
                       "tiny_area_fraction_strictly_below": SMALL_AREA, "boundary_rule": "Touches a raster edge"},
            "validation": distribution(val_rows, dict.fromkeys((p for p, _ in val_rows), val_sizes)),
            "hidden_test": distribution(hidden_rows, sizes)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("project", "archive", "sample", "submission"):
        parser.add_argument("--"+name, type=Path, required=True)
    parser.add_argument("--verify-zip-sha256", action="store_true",
                        help="Sequentially hash the existing ZIP, without extracting or decoding pixels")
    args = parser.parse_args()
    try:
        print(json.dumps(audit(args.project, args.archive, args.sample, args.submission,
                               args.verify_zip_sha256), indent=2, allow_nan=False))
    except (OSError, ValueError, AttributeError, KeyError, RuntimeError, BadZipFile) as error:
        parser.exit(1, f"Audit stopped: {error}\n")


if __name__ == "__main__":
    main()
