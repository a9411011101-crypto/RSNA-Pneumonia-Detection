"""Fixed Calibration-only E5-B gate on frozen TTA outputs."""
import argparse
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter
from zipfile import ZipFile
import json
import math
import random
import os

from results.E6.run_p1 import HERE, RESULTS, classify, frozen, read, sha, trace, transitions, write
from functools import partial
from results.E6.export_p1 import boxes
from src.e6_tta import arms, match
from src.leaderboard_batch import batches
from results.E7.round2.soft_nms_last import metrics
from src.e5_fusion import inputs
from src.progress import event, run_log, stage, work_progress
from src.rsna_ap import IOU_THRESHOLDS, image_precision
from src.rsna_reference import overlap

RUN_ID = "e6-e5-background-gate-calibration-v1"
GATE = .25
BOOTSTRAP_DRAWS = 20_000
SEED = 42


def flipped_xywh1024(row):
    return [[s, 0, 2*x, 2*y, 2*(u-x), 2*(v-y)] for s, x, y, u, v in row["boxes"]]


def validate_flip_rows(rows, ids, partition):
    if not isinstance(rows, list) or [r.get("patientId") for r in rows] != ids:
        raise ValueError("Flip batch IDs or order differ")
    for row in rows:
        fields = {"patientId", "frame_size", "boxes", "size" if partition == "test" else "source_png_size"}
        if set(row) != fields or row["frame_size"] != [512, 512]:
            raise ValueError("Flip row schema or coordinate frame differs")
        size = row["size"] if partition == "test" else row["source_png_size"]
        if (not isinstance(size, list) or len(size) != 2 or any(type(v) is not int or v <= 0 for v in size)
                or (partition != "test" and size != row["frame_size"])):
            raise ValueError("Invalid flip source image width/height")
        values = row["boxes"]
        if not isinstance(values, list) or len(values) > 300:
            raise ValueError("Invalid flip candidate count")
        for box in values:
            if (not isinstance(box, list) or len(box) != 5
                    or any(type(v) not in (int, float) or not math.isfinite(v) for v in box)):
                raise ValueError("Invalid flip candidate values")
            score, x, y, u, v = box
            if not (.001 <= score <= 1 and 0 <= x < u <= 512 and 0 <= y < v <= 512):
                raise ValueError("Flip score or box outside contract")


def load_flip(bundle, folder, partition, ids, acceptance):
    receipt = acceptance["partitions"][partition]
    prefix = partition + "/"
    manifest = bundle.read(prefix + "manifest.json")
    if sha(manifest) != receipt["manifest_sha256"]:
        raise ValueError("Private Manifest differs from accepted receipt")
    data = json.loads(manifest)
    folder.mkdir()
    for name in ["manifest.json", *data["files"]]:
        (folder/name).write_bytes(bundle.read(prefix+name))
    return batches(folder, data["settings"], ids, validator=partial(validate_flip_rows, partition=partition))


def tta_output(original, flip, policy):
    features = match(original, flipped_xywh1024(flip))
    updated = [[arms(b[0], f["r"])["T2"], *b[1:]] for b, f in zip(original, features, strict=True)]
    return trace(updated, policy)[0]


def apply_gate(rows, a, tta, probabilities):
    """Return fixed E5 arm, equal-count confidence control, and intervention metadata."""
    triggers = [i for i, (x, y) in enumerate(zip(a, tta, strict=True)) if not x and y]
    e5_suppressed = {i for i in triggers if probabilities[rows[i]["patientId"]] < GATE}
    ranked = sorted(triggers, key=lambda i: (max(b[1][0] for b in tta[i]), rows[i]["patientId"]))
    control_suppressed = set(ranked[:len(e5_suppressed)])
    arm = lambda suppressed: [[] if i in suppressed else boxes for i, boxes in enumerate(tta)]
    return arm(e5_suppressed), arm(control_suppressed), {
        "trigger_images": len(triggers), "interventions": len(e5_suppressed),
        "e5_suppressed": e5_suppressed, "control_suppressed": control_suppressed,
    }


def image_ap(kept, gt):
    values = [image_precision([(b[0], b[2:]) for _, b in kept], gt, t) for t in IOU_THRESHOLDS]
    return None if values[0] is None else sum(values) / len(values)


def summarize(rows, selected, cuts, tta_hits=None):
    report, matched = metrics(rows, selected, .05, cuts)
    report["new_zero_background_images"] = sum(not r["gt"] and bool(k) for r, k in zip(rows, selected, strict=True))
    report["background_fp_boxes"] = sum(len(k) for r, k in zip(rows, selected, strict=True) if not r["gt"])
    high = set()
    unique = set()
    for row, kept in zip(rows, selected, strict=True):
        hit, _ = classify(kept, row["gt"])
        high.update((row["patientId"], g) for g, i in hit.items() if overlap(dict(kept)[i][2:], row["gt"][g]) > .65)
        if tta_hits is not None:
            unique.update((row["patientId"], g) for g in hit if (row["patientId"], g) in tta_hits)
    report["high_iou_hits"] = len(high)
    report["tta_incremental_hits_retained"] = len(unique) if tta_hits is not None else None
    return report, matched, high


def bootstrap(rows, tta, arms, output):
    def checkpoint(payload):
        pending = output.with_suffix(".tmp")
        pending.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
        os.replace(pending, output)
    if output.exists():
        state = read(output)
        if state.get("draws") != BOOTSTRAP_DRAWS or state.get("seed") != SEED:
            raise ValueError("Bootstrap resume contract differs")
        values = state["values"]
        start = len(values)
        event(f"[Bootstrap] Resuming {start}/{BOOTSTRAP_DRAWS}")
    else:
        values, start = [], 0
    rng = random.Random(SEED)
    n = len(rows)
    per_image = {name: [image_ap(selected[i], rows[i]["gt"]) for i in range(n)]
                 for name, selected in {"TTA": tta, **arms}.items()}
    for _ in range(start):
        for __ in range(n): rng.randrange(n)
    with work_progress("Paired bootstrap", BOOTSTRAP_DRAWS-start, unit="draw") as tick:
        for draw in range(start, BOOTSTRAP_DRAWS):
            indices = [rng.randrange(n) for _ in range(n)]
            means = {}
            for name, scores_by_image in per_image.items():
                scores = [scores_by_image[i] for i in indices]
                valid = [x for x in scores if x is not None]
                means[name] = sum(valid)/len(valid)
            values.append({name: means[name]-means["TTA"] for name in arms})
            if (draw+1) % 1000 == 0:
                checkpoint({"draws": BOOTSTRAP_DRAWS, "seed": SEED, "completed": draw+1, "values": values})
            tick(completed=draw+1)
    checkpoint({"draws": BOOTSTRAP_DRAWS, "seed": SEED, "completed": BOOTSTRAP_DRAWS, "values": values})
    result = {}
    for name in arms:
        ordered = sorted(v[name] for v in values)
        result[name] = {"ci95": [ordered[499], ordered[19499]], "probability_positive": sum(x>0 for x in ordered)/len(ordered)}
    return result


def run(args):
    started = perf_counter()
    if args.output.exists():
        if set(p.name for p in args.output.iterdir()) != {"bootstrap-progress.json"}:
            raise FileExistsError(args.output)
    else:
        args.output.mkdir(parents=True)
    with run_log(args.logs):
        with stage("Source verification", "Calibration only"):
            rows, probabilities, allowed, e5_source = inputs(args.archive, args.receipt, args.split, args.classifier)
            if len(rows) != 2668 or set(probabilities) != allowed:
                raise ValueError("Calibration identity differs")
            order = read(args.split)["calibration"]
            lookup = {row["patientId"]: row for row in rows}
            rows = [lookup[pid] for pid in order]
            intake_hash = sha(args.intake.read_bytes())
            accepted = read(RESULTS/"E6/tta-external-results.json")["freeze"]["intake_sha256"]
            if intake_hash != accepted:
                raise ValueError("TTA intake differs")
        _, policies = frozen()
        cuts = read(HERE.parent/"round1/calibration.json")["protocol"]["gt_size_cutoffs"]
        acceptance = read(RESULTS/"E6/tta-external-source-receipt.json")
        with ZipFile(args.intake) as bundle, TemporaryDirectory(dir=args.output) as tmp:
            flips = load_flip(bundle, Path(tmp)/"calibration", "calibration", [r["patientId"] for r in rows], acceptance)
            selected = {"A": [], "TTA": []}
            with stage("Frozen A/TTA reconstruction"), work_progress("Calibration outputs", len(rows), unit="image") as tick:
                for row, flip in zip(rows, flips, strict=True):
                    selected["A"].append(trace(row["predictions"], policies["A"])[0])
                    selected["TTA"].append(tta_output(row["predictions"], flip, policies["A"]))
                    tick()
        e5, control, intervention = apply_gate(rows, selected["A"], selected["TTA"], probabilities)
        arms = {"E5_gate": e5, "confidence_control": control}
        with stage("Formal scoring"):
            tta_report, tta_hits, _ = summarize(rows, selected["TTA"], cuts)
            a_report, a_hits, _ = summarize(rows, selected["A"], cuts)
            incremental = {(pid, g) for pid, g, _ in tta_hits-a_hits}
            reports = {"A": a_report, "TTA": tta_report}
            matched = {}
            for name, values in arms.items():
                reports[name], matched[name], _ = summarize(rows, values, cuts, incremental)
            for name in arms:
                reports[name]["delta_ap_vs_tta"] = reports[name]["ap"]-tta_report["ap"]
                reports[name]["overall_recall_drop"] = tta_report["recall"]-reports[name]["recall"]
                reports[name]["small_recall_drop"] = tta_report["by_size"]["Small"]["recall"]-reports[name]["by_size"]["Small"]["recall"]
                reports[name]["tta_incremental_hits_total"] = len(incremental)
                reports[name]["tta_incremental_hits_retention"] = reports[name]["tta_incremental_hits_retained"]/len(incremental)
                reports[name]["unique_hit_loss_vs_tta"] = len(tta_hits-matched[name])
        with stage("Paired bootstrap", f"{BOOTSTRAP_DRAWS} draws, seed {SEED}"):
            intervals = bootstrap(rows, selected["TTA"], arms, args.output/"bootstrap-progress.json")
        gate = reports["E5_gate"]
        verdict = {
            "delta_ap": gate["delta_ap_vs_tta"] >= .005,
            "new_zero_background_reduced": gate["new_zero_background_images"] < tta_report["new_zero_background_images"],
            "better_than_equal_count_control": gate["ap"] > reports["confidence_control"]["ap"],
            "overall_recall": gate["overall_recall_drop"] <= .01,
            "small_recall": gate["small_recall_drop"] <= .02,
        }
        public_intervention = {k:v for k,v in intervention.items() if not isinstance(v,set)}
        summary = {"run_id": RUN_ID, "partition": "calibration", "policy": {"gate": GATE, "rule": "A empty and TTA nonempty and E5-B p < 0.25 => empty", "confidence_control": "same trigger group, suppress equal count by ascending maximum TTA confidence"}, "sources": {"e5": e5_source, "tta_intake_sha256": intake_hash}, "intervention": public_intervention, "reports": reports, "paired_bootstrap": intervals, "acceptance": {"checks": verdict, "status": "PASS" if all(verdict.values()) else "FAIL"}, "elapsed_seconds": perf_counter()-started}
        write(args.output/"summary.json", summary)
        event(f"[Completed] {summary['acceptance']['status']} | elapsed {summary['elapsed_seconds']:.2f}s")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("archive", "receipt", "split", "classifier", "intake", "output", "logs"):
        p.add_argument("--"+name, type=Path, required=True)
    run(p.parse_args())
