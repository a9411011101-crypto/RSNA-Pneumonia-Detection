"""Calibration-only inventory of existing detector candidates."""
import argparse
from collections import Counter
from math import inf, nextafter
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter, process_time
from zipfile import ZipFile

from results.E6.diagnose_background_ap import image_ap
from results.E6.run_p1 import HERE, RESULTS, classify, frozen, load_e1, load_e2, read, select, trace, transitions, write
from results.E6.run_p2 import load_e4
from results.E6.run_tta_external_cpu import flipped_xywh1024, load_flip, outputs
from src.dataset import sha256
from src.execution_monitor import resources
from src.progress import work_progress
from src.rsna_ap import IOU_THRESHOLDS, box_assignments
from src.rsna_reference import overlap


def matched(boxes, gt, threshold):
    pairs = box_assignments([(p[0], p[2:]) for _, p in boxes], gt, nextafter(threshold, inf))
    return {g: i for i, g, _ in pairs if g is not None}


def coverage(boxes, gt, threshold):
    return {i for i, target in enumerate(gt) if any(overlap(p[2:], target) > threshold for p in boxes)}


def compare(rows, e2, e4, flips, policies, cuts):
    counts = {key: Counter() for key in ("B", "TTA", "pair", "P1_donor", "E2", "E4-H")}
    thresholds = {f"{v:.2f}": Counter() for v in IOU_THRESHOLDS}
    with work_progress("Calibration complement", len(rows), unit="image") as tick:
        for row, second, fourth, flip in zip(rows, e2, e4, flips, strict=True):
            raw, gt = row["predictions"], row["gt"]
            b = trace(raw, policies["B"])[0]
            tta = outputs(raw, flip, policies["A"], "T2")
            bm, bk = classify(b, gt)
            tm, tk = classify(tta, gt)
            a = trace(raw, policies["A"])[0]
            a_ids = {i for i, _ in a}
            for name, boxes, errors in (("B", b, bk), ("TTA", tta, tk)):
                ap = image_ap(boxes, gt)
                counts[name].update(errors.values())
                counts[name]["ap_sum"] += ap or 0
                counts[name]["ap_images"] += ap is not None
            pair = counts["pair"]
            transitions(bm, tm, gt, cuts, pair)
            pair["common"] += len(bm.keys() & tm.keys())
            for label, old, new in (("TTA", b, tta), ("B", tta, b)):
                pair[f"{label}_empty_to_boxed"] += not old and bool(new)
                pair[f"{label}_new_zero_background"] += not gt and not old and bool(new)
            pair["shared_background_images"] += not gt and bool(b) and bool(tta)
            for key, threshold in zip(thresholds, IOU_THRESHOLDS):
                left, right = matched(b, gt, threshold), matched(tta, gt, threshold)
                delta = thresholds[key]
                transitions(left, right, gt, cuts, delta)
                delta["common"] += len(left.keys() & right.keys())
                delta["B_only_from_A"] += sum(b[i][0] in a_ids for g, i in left.items() if g not in right)
                delta["TTA_only_from_A"] += sum(tta[i][0] in a_ids for g, i in right.items() if g not in left)
            donor, _ = select(raw, second["predictions"], b)
            if donor:
                donor_counts = counts["P1_donor"]
                donor_counts["selected"] += 1
                diagnostic = sorted([*b, (300 + donor[0], donor[1])], key=lambda item: (-item[1][0], item[0]))
                pm, pk = classify(diagnostic, gt)
                donor_counts.update([pk[300 + donor[0]]])
                independent = {g: i for g, i in pm.items() if i == 300 + donor[0] and g not in tm}
                transitions({}, independent, gt, cuts, donor_counts)
            tta_boxes = [p for _, p in tta]
            archived = [*raw, *flipped_xywh1024(flip)]
            for threshold in (.50, .65):
                operational = coverage(tta_boxes, gt, threshold)
                full = coverage(archived, gt, threshold)
                for name, source in (("E2", second), ("E4-H", fourth)):
                    boxes = source["predictions"]
                    c = counts[name]
                    for label, usable in (("all", boxes), ("low", [p for p in boxes if p[0] <= .10])):
                        hits = coverage(usable, gt, threshold)
                        for scope, reference in (("output", operational), ("archive", full)):
                            delta = Counter()
                            transitions({}, dict.fromkeys(hits - reference), gt, cuts, delta)
                            c.update({f"{scope}_{threshold:.2f}_{label}_{k}": v for k, v in delta.items()})
            for name, source in (("E2", second), ("E4-H", fourth)):
                c = counts[name]
                boxes = source["predictions"]
                c["boxes"] += len(boxes)
                c["overlap_tta_ge_050"] += sum(any(overlap(p[2:], t[2:]) >= .50 for t in tta_boxes) for p in boxes)
                c["background_boxes"] += len(boxes) if not gt else 0
                c["exposed_empty_background_images"] += not gt and not tta and bool(boxes)
            tick()
    return counts, thresholds


def run(args):
    if args.output.exists():
        raise FileExistsError(args.output)
    started, cpu = perf_counter(), process_time()
    path = RESULTS / "E6"
    formal = read(path / "tta-external-results.json")
    intake_sha = sha256(args.intake, show_progress=True)
    if intake_sha != formal["freeze"]["intake_sha256"]:
        raise ValueError("TTA intake hash differs")
    rows, sources = load_e1(args.archive, args.split)
    e2, _, e2_source = load_e2(args.e2, rows)
    e4, e4_source = load_e4(args.e4, rows)
    _, policies = frozen()
    cuts = read(HERE.parent / "round1/calibration.json")["protocol"]["gt_size_cutoffs"]
    with ZipFile(args.intake) as bundle, TemporaryDirectory(dir=args.output.parent) as tmp:
        flips = load_flip(bundle, Path(tmp) / "calibration", "calibration",
                          [r["patientId"] for r in rows], read(path / "tta-external-source-receipt.json"))
        counts, thresholds = compare(rows, e2, e4, flips, policies, cuts)
    expected = {"B": read(path / "p1-calibration.json")["reports"]["B"]["ap"],
                "TTA": formal["validation"]["calibration"]["metrics"]["T2"]["ap"]}
    for name, ap in expected.items():
        c = counts[name]
        c["ap"] = c["ap_sum"] / c["ap_images"]
        if abs(c["ap"] - ap) > 1e-12:
            raise ValueError(f"{name} AP parity failed")
    write(args.output, {"run_id": "e6-existing-rescue-complement-v1", "images": len(rows),
                        "counts": counts, "by_iou": thresholds, "sources": {
                            **sources, "E2": e2_source, "E4-H": e4_source, "intake_sha256": intake_sha},
                        "wall_seconds": perf_counter() - started, "cpu_seconds": process_time() - cpu,
                        "resources_at_finish": resources(args.output.parent)})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("archive", "e2", "split", "intake", "e4", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    run(parser.parse_args())
