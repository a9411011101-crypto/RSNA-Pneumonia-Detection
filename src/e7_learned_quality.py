"""CPU preparation and synthetic smoke for E7 Train-only candidate quality."""

import argparse
import csv
import hashlib
import math
from collections import Counter, defaultdict
from pathlib import Path

from .analysis import read_json
from .dataset import sha256, write_json
from .e1 import REPO, cache_paths, layout, verified_split
from .progress import stage
from .rsna_reference import overlap
from .run import box_assignments

CONFIG = REPO / "configs/E7-learned-quality.json"
ROLES = ("detector_fit", "detector_dev", "quality_fit", "quality_dev")
FEATURES = ("confidence", "area_fraction", "log_aspect", "center_x", "center_y",
            "max_neighbor_iou", "neighbors_iou_ge_010", "stronger_neighbors_iou_ge_010",
            "linear_score", "linear_loss")


def rank_id(pid, cls, seed):
    return hashlib.sha256(f"{seed}|{cls}|{pid}".encode()).digest(), pid


def partition(train, validation_ids, cfg):
    """Create four disjoint Train-only roles, stratified by original image class."""
    ids = [row["patientId"] for row in train]
    if not ids or len(set(ids)) != len(ids) or set(ids) & set(validation_ids):
        raise ValueError("Train IDs are empty, repeated or overlap fixed Validation")
    classes = defaultdict(list)
    for row in train:
        if not row["patientId"] or not row["class"]:
            raise ValueError("Training patient or class is missing")
        classes[row["class"]].append(row["patientId"])
    roles = {name: [] for name in ROLES}
    counts = {name: {} for name in ROLES}
    seed = cfg["seed"]
    for cls, members in sorted(classes.items()):
        ranked = sorted(members, key=lambda pid: rank_id(pid, cls, seed))
        unseen = round(len(ranked)*cfg["unseen_fraction"])
        det_dev = round((len(ranked)-unseen)*cfg["detector_dev_fraction_within_seen"])
        qual_dev = round(unseen*cfg["quality_dev_fraction_within_unseen"])
        parts = (ranked[unseen+det_dev:], ranked[unseen:unseen+det_dev],
                 ranked[qual_dev:unseen], ranked[:qual_dev])
        if any(not part for part in parts):
            raise ValueError(f"A study role is empty for class {cls}")
        for name, part in zip(ROLES, parts, strict=True):
            roles[name].extend(part)
            counts[name][cls] = len(part)
    if set().union(*map(set, roles.values())) != set(ids) or sum(map(len, roles.values())) != len(ids):
        raise ValueError("Role coverage or exclusivity failed")
    return roles, counts


def prepare(project, out):
    if not out.resolve().is_relative_to((project / "E7" / "learned-quality").resolve()):
        raise ValueError("Choose a private run directory under E7/learned-quality")
    cfg = read_json(CONFIG)
    _, split = layout(project)
    cache, sidecar = cache_paths(project)
    with stage("Verify formal split and hash annotation sources"):
        baseline = read_json(REPO / "configs/E0.json")["rerun"]
        groups, _ = verified_split(split, baseline)
        sources = {name: sha256(project/"stage_2"/name) for name in baseline["source_csv_hashes"]}
        if sources != baseline["source_csv_hashes"]:
            raise ValueError("Original Stage 2 annotation hash mismatch")
        if not cache.is_file() or not sidecar.is_file():
            raise FileNotFoundError("Formal dataset cache ZIP or sidecar is missing")
        with (split/"train_split.csv").open(encoding="utf-8-sig", newline="") as stream:
            train = list(csv.DictReader(stream))
        if set(r["patientId"] for r in train) != set(groups["train"]):
            raise ValueError("Train membership changed after split verification")
        roles, counts = partition(train, groups["val"], cfg)
    receipt = {"protocol": cfg["protocol"], "run_id": out.name, "state": "split_verified_gpu_unrun",
               "configuration_sha256": sha256(CONFIG), "implementation_sha256": sha256(Path(__file__)),
               "source_csv_sha256": sources, "formal_split_sha256": baseline["split_hashes"],
               "formal_split_manifest_sha256": sha256(split/"manifest.json"),
               "cache_sidecar_sha256": sha256(sidecar), "cache_validation": "presence only; verify before staging",
               "class_counts": counts,
               "role_sizes": {k:len(v) for k,v in roles.items()}}
    if out.exists():
        path = out/"private_roles.json"
        if not path.is_file() or not (out/"plan_receipt.json").is_file():
            raise ValueError("Incomplete plan; preserve it and choose a new run directory")
        receipt["private_roles_sha256"] = sha256(path)
        if read_json(path) != roles or read_json(out/"plan_receipt.json") != receipt:
            raise ValueError("Existing plan or sources changed; choose a new run directory")
        return receipt
    out.mkdir(parents=True, exist_ok=False)
    write_json(out/"private_roles.json", roles)
    receipt["private_roles_sha256"] = sha256(out/"private_roles.json")
    write_json(out/"plan_receipt.json", receipt)
    return receipt


def candidate_features(boxes, width, height, *, iou_cut=.50):
    """Features depend only on archived candidates. Boxes are score,x,y,w,h."""
    if width <= 0 or height <= 0 or len(boxes) > 300:
        raise ValueError("Invalid image dimensions or archive cap")
    if any(len(b) != 5 or not all(map(math.isfinite,b)) or not (
        .001 <= b[0] <= 1 and 0 <= b[1] < b[1]+b[3] <= width
        and 0 <= b[2] < b[2]+b[4] <= height) for b in boxes):
        raise ValueError("Invalid candidate archive record")
    matrix = [[0.0] * len(boxes) for _ in boxes]
    for i, a in enumerate(boxes):
        for j in range(i):
            matrix[i][j] = matrix[j][i] = overlap(a[1:], boxes[j][1:])
    remaining = {i:b[0] for i,b in enumerate(boxes)}
    decayed = {}
    while remaining:
        i = min(remaining, key=lambda j:(-remaining[j],j))
        decayed[i] = remaining.pop(i)
        for j in remaining:
            if matrix[i][j] > iou_cut:
                remaining[j] *= 1-matrix[i][j]
    return [(score,w*h/(width*height),math.log(w/h),(x+w/2)/width,(y+h/2)/height,
             max(matrix[i],default=0.),sum(v>=.10 for v in matrix[i]),
             sum(v>=.10 and (-boxes[j][0],j)<(-score,i) for j,v in enumerate(matrix[i])),
             decayed[i],score-decayed[i]) for i,(score,x,y,w,h) in enumerate(boxes)]


def assignment_labels(boxes, gt):
    """Freeze labels under original score order; GT stays outside the features."""
    matches = box_assignments([(b[0],b[1:]) for b in boxes],gt,.50)
    hit_gt = {g for _,g,_ in matches if g is not None}
    labels = [None]*len(boxes)
    for i, g, _ in matches:
        labels[i] = {"tp":int(g is not None),
                     "max_iou":max((overlap(boxes[i][1:], target) for target in gt), default=None),
                     "background_fp":not gt,
                     "duplicate_fp":g is None and any(overlap(boxes[i][1:],gt[j]) >= .50 for j in hit_gt)}
    return labels


def fit_classifier(features, target, c=1.0):
    """Fit an inference-ready standardizer and Logistic Regression to fit only."""
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler

    if len(features) != len(target) or set(target) != {0,1}:
        raise ValueError("Fit requires paired features and both binary labels")
    return make_pipeline(StandardScaler(), LogisticRegression(C=c, solver="lbfgs", max_iter=500)).fit(
        features,target)


def rescore(boxes, quality_scores, weight):
    """Blend scores in original archive order without changing geometry."""
    if not 0 <= weight <= 1 or len(boxes) != len(quality_scores) or any(
        not math.isfinite(p) or not 0 <= p <= 1 for p in quality_scores
    ):
        raise ValueError("Candidate quality scores or blend weight are invalid")
    return [((1-weight)*box[0]+weight*p, *box[1:])
            for box,p in zip(boxes,quality_scores,strict=True)]


def synthetic_smoke():
    """Exercise fit and inference on fabricated boxes only."""
    pos = [[.52,10,10,20,20],[.38,11,10,20,20],[.20,55,55,15,15]]
    neg = [[.26,3,40,25,12],[.12,40,8,12,15]]
    features = candidate_features(pos,100,100) + candidate_features(neg,100,100)
    targets = [r["tp"] for r in assignment_labels(pos,[[10,10,20,20]]) + assignment_labels(neg,[])]
    model = fit_classifier(features, targets)
    predicted = model.predict_proba(candidate_features(pos,100,100))[:,1]
    if len(predicted) != 3 or not all(0 <= x <= 1 for x in predicted):
        raise ValueError("Unexpected synthetic model inference")
    return {"synthetic_only":True,"fit_candidates":len(targets),"classes":dict(Counter(targets)),
            "features":len(FEATURES),"inference_candidates":len(predicted)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="mode", required=True)
    commands.add_parser("smoke")
    plan = commands.add_parser("plan")
    plan.add_argument("--project", type=Path, required=True)
    plan.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.mode == "smoke":
        print(synthetic_smoke())
    else:
        print(prepare(args.project,args.output)["role_sizes"])


if __name__ == "__main__":
    main()
