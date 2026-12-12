"""TFM-01: fixed, GT-free midpoint on retained TTA coordinates."""
import hashlib
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter
from zipfile import ZipFile

from results.E6.run_e5_background_gate import flipped_xywh1024, load_flip, summarize
from results.E6.run_p1 import HERE, RESULTS, bootstrap, classify, frozen, load_e1, read, trace, write
from results.E6.tta_localization import assignments
from results.E7.round2.soft_nms_last import size_index
from src.e6_tta import arms, inverse, match
from src.progress import work_progress
from src.rsna_ap import IOU_THRESHOLDS


def midpoint(box, other):
    x, y, w, h = box
    u, v, r, s = other
    xx, yy = (x + u) / 2 + (r-w) / 4, (y + v) / 2 + (s-h) / 4
    return [xx, yy, w, h] if 0 <= xx <= 1024-w and 0 <= yy <= 1024-h else box


def main():
    start = perf_counter()
    out = Path("_inbox/E6/tfm01-calibration.json")
    if out.exists():
        raise FileExistsError(out)
    intake = Path("_inbox/E6/tta/e6-tta-flip-v14-cpu-intake.zip")
    official = read(RESULTS/"E6/tta-external-results.json")
    with intake.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    if digest != official["freeze"]["intake_sha256"]:
        raise ValueError("Unexpected TTA intake")
    rows, sources = load_e1(Path("_inbox/E3/E3_E1_NMS_Calibration.zip"),
                           Path("_inbox/E3/e3_confidence_phase1_v1/private_split.json"))
    cuts = read(HERE.parent/"round1/calibration.json")["protocol"]["gt_size_cutoffs"]
    policy = frozen()[1]["A"]
    names = ("D0", "D1", "D3")
    outputs = {name: [] for name in names}
    changes = Counter()
    hits_a = set()
    with ZipFile(intake) as bundle, TemporaryDirectory(dir="_inbox/E6") as tmp:
        flips = load_flip(bundle, Path(tmp)/"calibration", "calibration",
                          [r["patientId"] for r in rows], read(RESULTS/"E6/tta-external-source-receipt.json"))
        with work_progress("TFM-01 coordinate comparison", len(rows), unit="image") as tick:
            for row, flip in zip(rows, flips, strict=True):
                raw = row["predictions"]
                aligned = flipped_xywh1024(flip)
                pairs = match(raw, aligned, include_source_index=True)
                base = trace([[arms(b[0], f["r"])["T2"], *b[1:]]
                              for b, f in zip(raw, pairs, strict=True)], policy)[0]
                control, trial = [], []
                for i, box in base:
                    j = pairs[i].get("flip_index")
                    other = inverse(aligned[j]) if j is not None else raw[i]
                    coords = midpoint(box[2:], other[2:]) if j is not None else box[2:]
                    changes["paired"] += j is not None
                    changes["moved"] += coords != box[2:]
                    assert coords[2:] == box[4:]
                    trial.append((i, [*box[:2], *coords]))
                    control.append((i, [*box[:2], *other[2:]] if other[0] > raw[i][0] else box))
                for name, value in zip(names, (base, control, trial), strict=True):
                    outputs[name].append(value)
                ha, _ = classify(trace(raw, policy)[0], row["gt"])
                hits_a.update((row["patientId"], g, size_index(row["gt"][g], cuts)) for g in ha)
                tick()
    reports, hits = {}, {}
    for name in names:
        reports[name], hits[name], _ = summarize(rows, outputs[name], cuts)
        reports[name]["fp_types"] = dict(sum((Counter(classify(k, r["gt"])[1].values())
                                            for r, k in zip(rows, outputs[name], strict=True)), Counter()))
    expected = official["validation"]["calibration"]["metrics"]["T2"]
    if any(abs(reports["D0"][k]-expected[k]) > 1e-12 for k in ("ap","tp","fp","fn")):
        raise ValueError("D0 parity failed")
    expected_d1 = read(RESULTS/"E6/tta-localization.json")["reports"]["D1"]["ap"]
    if abs(reports["D1"]["ap"]-expected_d1) > 1e-12:
        raise ValueError("D1 parity failed")
    for name in names:
        reports[name]["tta_new_retained"] = len((hits["D0"]-hits_a) & hits[name])
        reports[name]["gains"] = dict(Counter(str(s) for _,_,s in hits[name]-hits["D0"]))
        reports[name]["losses"] = dict(Counter(str(s) for _,_,s in hits["D0"]-hits[name]))
    for threshold in IOU_THRESHOLDS:
        stats = {name: Counter() for name in names}
        for r, *selected in zip(rows, *(outputs[n] for n in names), strict=True):
            old = set(assignments(selected[0], r["gt"], threshold).values())
            for name, boxes in zip(names, selected, strict=True):
                new = set(assignments(boxes, r["gt"], threshold).values())
                stats[name].update(hits=len(new), gained=len(new-old), lost=len(old-new))
        for name in names:
            reports[name].setdefault("threshold_hits", {})[str(threshold)] = dict(stats[name])
    paired = bootstrap(rows, outputs, names)
    write(out, {"run_id":"TFM-01", "images":len(rows), "sources":{**sources,"intake":digest},
                "changes":dict(changes), "reports":reports,"paired":paired,
                "seconds":perf_counter()-start})


if __name__ == "__main__":
    main()
