"""Score saved E1/E2 Validation predictions using the published RSNA metric."""
import argparse
import math
from pathlib import Path
from statistics import fmean

from .dataset import sha256, write_json
from .e3 import ROOT, preflight
from .run import box_assignments

IOU_THRESHOLDS = tuple(i / 100 for i in range(40, 76, 5))
EVALUATION_URL = "https://www.kaggle.com/competitions/rsna-pneumonia-detection-challenge/overview/evaluation"
EMPTY_IMAGES_URL = "https://www.kaggle.com/competitions/rsna-pneumonia-detection-challenge/discussion/64341"


def image_precision(predictions, targets, threshold):
    """Return None for a double-empty image. Predictions are (score, XYWH)."""
    if not predictions and not targets:
        return None
    if not predictions or not targets:
        return 0.0
    # The common matcher accepts >=. The next float enforces the published > rule.
    matching = box_assignments(predictions, targets, math.nextafter(threshold, math.inf))
    tp = sum(target is not None for _, target, _ in matching)
    return tp / (len(predictions) + len(targets) - tp)


def score(rows, confidence):
    """Compute the image mean for an explicit submission confidence cutoff."""
    if not 0 <= confidence <= 1:
        raise ValueError("Confidence must be in [0, 1]")
    scores = {f"{threshold:.2f}": [] for threshold in IOU_THRESHOLDS}
    seen = set()
    positive = background_with_predictions = empty_positive = submitted_boxes = 0
    for row in rows:
        patient = row["patientId"]
        if patient in seen:
            raise ValueError("Duplicate evaluation patient ID")
        seen.add(patient)
        targets = row["gt"]
        predictions = [(box[0], box[2:]) for box in row["predictions"] if box[0] > confidence]
        submitted_boxes += len(predictions)
        positive += bool(targets)
        empty_positive += bool(targets) and not predictions
        background_with_predictions += not targets and bool(predictions)
        for threshold in IOU_THRESHOLDS:
            precision = image_precision(predictions, targets, threshold)
            if precision is not None:
                scores[f"{threshold:.2f}"].append(precision)
    included = positive + background_with_predictions
    if not included:
        raise ValueError("No images contribute to RSNA AP")
    mean_by_iou = {threshold: fmean(values) for threshold, values in scores.items()}
    return {"confidence_strictly_above": confidence, "mean_image_ap": fmean(mean_by_iou.values()),
            "mean_image_precision_by_iou": mean_by_iou, "total_images": len(seen),
            "positive_images": positive, "positive_images_without_predictions": empty_positive,
            "background_images_with_predictions": background_with_predictions,
            "excluded_double_empty_images": len(seen) - included, "scored_images": included,
            "submitted_boxes": submitted_boxes}


def evaluate_saved(inbox, output):
    if output.exists():
        raise FileExistsError(f"Choose a new output path: {output}")
    inputs, sources, _, _ = preflight(inbox)
    results = {}
    for model, (rows, settings) in inputs.items():
        if (settings["floor"], settings["nms_iou"], settings["max_det"], settings["coordinate_space"]) != (
                .001, .70, 300, "1024px XYWH"):
            raise ValueError("Unexpected saved-candidate protocol")
        results[model] = {"source": sources[model],
                          "images_at_saved_max_det": sum(len(r["predictions"]) == 300 for r in rows),
                          "saved_candidates": score(rows, .001),
                          "fixed_e3_operating_point": score(rows, .10)}
    write_json(output, {"metric": "local RSNA competition-style mean image AP",
                        "evaluation_sources": [EVALUATION_URL, EMPTY_IMAGES_URL],
                        "iou_thresholds_strictly_above": IOU_THRESHOLDS,
                        "matching": "descending confidence; highest available IoU; ties use input prediction order and last GT index",
                        "split": "internal Stage 2 Validation",
                        "post_nms_iou": .70, "saved_confidence_floor": .001, "max_det": 300,
                        "implementation_sha256": {name: sha256(ROOT / name) for name in (
                            "src/rsna_ap.py", "src/run.py", "src/e3.py")},
                        "results": results})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inbox", type=Path, default=ROOT / "_inbox")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    evaluate_saved(args.inbox, args.output)
