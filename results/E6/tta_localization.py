"""Calibration-only paired geometry diagnostic."""
import hashlib
import math
from collections import Counter, defaultdict
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter
from zipfile import ZipFile

import numpy as np

from results.E6.run_e5_background_gate import flipped_xywh1024, load_flip, summarize
from results.E6.run_p1 import HERE, RESULTS, bootstrap, classify, frozen, load_e1, read, trace, write
from results.E7.round2.e1_transfer_complement import quantiles
from results.E7.round2.soft_nms_last import size_index
from src.e6_tta import arms, inverse, match
from src.progress import work_progress
from src.rsna_ap import IOU_THRESHOLDS
from src.rsna_reference import overlap
from src.run import box_assignments


def assignments(kept, gt, threshold):
    return {kept[i][0]: g for i, g, _ in box_assignments(
        [(b[0], b[2:]) for _, b in kept], gt, math.nextafter(threshold, math.inf))
        if g is not None}


def compare_image(row, flip, policy, cuts):
    raw, gt = row["predictions"], row["gt"]
    flipped = flipped_xywh1024(flip)
    pairs = match(raw, flipped, include_source_index=True)
    base = trace([[arms(b[0], f["r"])["T2"], *b[1:]]
                  for b, f in zip(raw, pairs, strict=True)], policy)[0]
    identity = assignments(base, gt, .40)
    control, oracle, samples = [], [], []
    for i, box in base:
        original = raw[i]
        assert original[2:] == box[2:]
        j = pairs[i].get("flip_index")
        other = inverse(flipped[j]) if j is not None else original
        control.append((i, [*box[:2], *other[2:]] if other[0] > original[0] else box))
        g = identity.get(i)
        candidate = box
        if j is not None and g is not None:
            v, best = max((overlap(other[2:], target), k) for k, target in enumerate(gt))
            if best == g and v > 0:
                u = overlap(original[2:], gt[g])
                f = pairs[i]
                samples.append((size_index(gt[g], cuts), u, v, other[0]-original[0],
                                f["log_width"], f["log_height"], f["center_dx"], f["center_dy"],
                                f["paired_iou"]))
                if v > u:
                    candidate = [*box[:2], *other[2:]]
        oracle.append((i, candidate))
    return base, control, oracle, samples, sum(pairs[i]["paired"] for i, _ in base)


def distribution(samples):
    deltas = [v-u for _, u, v, *_ in samples]
    return {"n": len(samples), "original_better": sum(x < 0 for x in deltas),
            "flip_better": sum(x > 0 for x in deltas), "ties": sum(x == 0 for x in deltas),
            "flip_minus_original": quantiles(deltas),
            "crossings": {str(t): [sum(u <= t < v for _, u, v, *_ in samples),
                                   sum(v <= t < u for _, u, v, *_ in samples)]
                          for t in IOU_THRESHOLDS}}


def signals(rows, images):
    strata = defaultdict(list)
    samples = [s for image in images for s in image]
    for row, image in zip(rows, images, strict=True):
        decisive = [(v-u, d) for _, u, v, d, *_ in image if v != u]
        strata[row["group"]].append([sum((d > 0) == (delta > 0) for delta, d in decisive),
                                     len(decisive)])
    groups = [np.array(strata[k]) for k in sorted(strata)]
    correct, n = sum(a.sum(axis=0) for a in groups)
    rng = np.random.default_rng(42)
    draws = []
    with work_progress("Confidence accuracy bootstrap", 20000, unit="draw") as tick:
        for _ in range(20000):
            numerator, denominator = sum(a[rng.integers(len(a), size=len(a))].sum(axis=0)
                                         for a in groups)
            if denominator:
                draws.append(numerator/denominator)
            tick()
    matrix = np.asarray([[v-u, d, w, h, w+h, x, y, pair]
                         for _, u, v, d, w, h, x, y, pair in samples])
    return {"correct": int(correct), "n": int(n), "accuracy": float(correct/n),
            "ci95": np.quantile(draws, [.025, .975]).tolist(),
            "pearson": dict(zip(("confidence", "log_width", "log_height", "log_area",
                                 "center_x", "center_y", "pair_iou"),
                                np.corrcoef(matrix.T)[0, 1:].tolist()))}


def main():
    start = perf_counter()
    intake = Path("_inbox/E6/tta/e6-tta-flip-v14-cpu-intake.zip")
    official = read(RESULTS/"E6/tta-external-results.json")
    with intake.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    if digest != official["freeze"]["intake_sha256"]:
        raise ValueError("Intake identity differs")
    rows, sources = load_e1(Path("_inbox/E3/E3_E1_NMS_Calibration.zip"),
                           Path("_inbox/E3/e3_confidence_phase1_v1/private_split.json"))
    cuts = read(HERE.parent/"round1/calibration.json")["protocol"]["gt_size_cutoffs"]
    policy = frozen()[1]["A"]
    acceptance = read(RESULTS/"E6/tta-external-source-receipt.json")
    names = ("D0", "D1", "D2")
    outputs = {name: [] for name in (*names, "A")}
    images, paired, background_paired = [], 0, 0
    with ZipFile(intake) as bundle, TemporaryDirectory(dir="_inbox/E6") as tmp:
        flips = load_flip(bundle, Path(tmp)/"calibration", "calibration",
                          [r["patientId"] for r in rows], acceptance)
        with work_progress("Paired geometry", len(rows), unit="image") as tick:
            for row, flip in zip(rows, flips, strict=True):
                d0, d1, d2, samples, count = compare_image(row, flip, policy, cuts)
                for name, value in zip(names, (d0, d1, d2), strict=True):
                    outputs[name].append(value)
                outputs["A"].append(trace(row["predictions"], policy)[0])
                images.append(samples)
                paired += count
                if not row["gt"]:
                    background_paired += count
                tick()
    reports, hits = {}, {}
    for name, selected in outputs.items():
        reports[name], tagged, _ = summarize(rows, selected, cuts)
        hits[name] = {(p, g) for p, g, _ in tagged}
        reports[name]["fp_types"] = dict(sum((Counter(classify(k, r["gt"])[1].values())
                                             for r, k in zip(rows, selected, strict=True)), Counter()))
    expected = official["validation"]["calibration"]["metrics"]["T2"]
    if any(abs(reports["D0"][k] - expected[k]) > 1e-12 for k in ("ap", "tp", "fp", "fn")):
        raise ValueError("D0 parity failed")
    added = hits["D0"] - hits["A"]
    reports["D0"]["new_tta_hits"] = len(added)
    for name in names[1:]:
        reports[name]["retained_new_tta_hits"] = len(hits[name] & added)
        reports[name]["gained"], reports[name]["lost"] = (
            len(hits[name]-hits["D0"]), len(hits["D0"]-hits[name]))
    for threshold in IOU_THRESHOLDS:
        for name in names:
            counts = Counter()
            for row, base, alt in zip(rows, outputs["D0"], outputs[name], strict=True):
                old = set(assignments(base, row["gt"], threshold).values())
                new = set(assignments(alt, row["gt"], threshold).values())
                counts.update(hits=len(new), gained=len(new-old), lost=len(old-new))
                for g in old-new:
                    counts[f"lost_size_{size_index(row['gt'][g], cuts)}"] += 1
            reports[name].setdefault("threshold_hits", {})[str(threshold)] = dict(counts)
    proceed = reports["D2"]["ap"] > reports["D0"]["ap"] and any(
        a["gained"] > a["lost"] for a in reports["D2"]["threshold_hits"].values())
    samples = [s for image in images for s in image]
    write(RESULTS/"E6/tta-localization.json", {
        "run_id": "e6-tta-localization-cal-v1", "partition": "calibration",
        "sources": {**sources, "intake": digest}, "images": len(rows),
        "boxes": reports["D0"]["tp"]+reports["D0"]["fp"], "paired": paired,
        "background_paired": background_paired,
        "same_lesion": distribution(samples),
        "by_size": {name: distribution([s for s in samples if s[0] == i])
                    for i, name in enumerate(("Small", "Medium", "Large"))},
        "reports": reports, "signals": signals(rows, images) if proceed else None,
        "bootstrap": bootstrap(rows, outputs, names) if proceed else None,
        "seconds": perf_counter()-start})


if __name__ == "__main__":
    main()
