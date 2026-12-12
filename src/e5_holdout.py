"""Independent E5-D scoring of the five frozen operating points."""
import argparse
import csv
import hashlib
import io
import json
import platform
import subprocess
from pathlib import Path
from time import perf_counter, process_time
from zipfile import ZipFile

from .dataset import sha256, write_json
from .e1 import REPO
from .e5_fusion import METHODS, MIN_RECALL, accepted, digest, inputs, verify_freeze
from .leaderboard_audit import load_reference
from .progress import event, remaining_time, run_log, stage, work_progress
from .rsna_ap import IOU_THRESHOLDS, image_precision, score
from .run import box_assignments
from .s1_localization import overlap
from .s2_scaling import size_index, split_rows

APPROVED = "4c6ae4f0ed9f57826e2d7fe5aa162d72faed4db6"
FREEZE = REPO / "results/E5/calibration"
DRAWS, SEED, BATCH = 20_000, 42, 250
SIZES = ("Small", "Medium", "Large")


def approved_file(path):
    name = path.relative_to(REPO).as_posix()
    original = subprocess.check_output(["git", "show", f"{APPROVED}:{name}"], cwd=REPO)
    actual = path.read_bytes()
    if actual != original and actual.replace(b"\r\n", b"\n") != original:
        raise ValueError(f"Approved artifact differs: {name}")
    return hashlib.sha256(actual).hexdigest()


def load_frozen(archive, receipt, split, classifier):
    verified = verify_freeze(FREEZE)
    names = ("freeze_manifest.json", *verified["files"], "report-manifest.json")
    authority = {name: approved_file(FREEZE / name) for name in names}
    protocol = json.loads((FREEZE / "search_protocol.json").read_bytes())
    for name, expected in protocol["implementation"].items():
        source = (REPO / "src" / name).read_bytes()
        lf = source.replace(b"\r\n", b"\n")
        if expected not in {hashlib.sha256(b).hexdigest() for b in (lf, lf.replace(b"\n", b"\r\n"))}:
            raise ValueError(f"Frozen implementation changed: {name}")
    _, _, calibration_ids, provenance = inputs(archive, receipt, split, classifier)
    if provenance != protocol["sources"]:
        raise ValueError("Holdout inputs differ from the freeze")
    rows, best = load_reference(None, archive, receipt)
    _, holdout = split_rows(rows, split, receipt, best)
    allowed = {r["patientId"] for r in holdout}
    if len(holdout) != 2669 or len(allowed) != 2669 or allowed & calibration_ids:
        raise ValueError("Unexpected Holdout membership")
    with ZipFile(classifier) as bundle:
        member, = (n for n in bundle.namelist() if Path(n).name == "classification_scores.csv")
        scores = {r["patientId"]: float(r["lung_opacity_score"])
                  for r in csv.DictReader(io.StringIO(bundle.read(member).decode()))
                  if r["patientId"] in allowed}
    if scores.keys() != allowed:
        raise ValueError("Classifier Holdout IDs differ")
    seed_summary = REPO / "results/S1/summary.json"
    s2_summary = REPO / "results/S2/summary.json"
    authority.update({"s1_sha256": approved_file(seed_summary), "s2_sha256": approved_file(s2_summary)})
    cuts = json.loads(seed_summary.read_bytes())["gt_area_tertile_cutoffs_px2"]
    s2 = json.loads(s2_summary.read_bytes())
    if cuts != s2["settings"]["gt_area_cutoffs_px2"]:
        raise ValueError("S1/S2 size cutoffs differ")
    return holdout, scores, verified["selection"], cuts, s2["holdout"]["baseline"], authority, provenance


def diagnose(kept, gt):
    assignments = box_assignments([(box[0], box[2:]) for _, box in kept], gt, .50)
    matched = {g: kept[i][0] for i, g, _ in assignments if g is not None}
    fp = {kept[i][0] for i, g, _ in assignments if g is None}
    duplicates = {original for original, box in kept if original in fp and
                  any(overlap(box[2:], gt[g]) >= .50 for g in matched)}
    localization = {g for g, target in enumerate(gt) if g not in matched and kept
                    and max(overlap(box[2:], target) for _, box in kept) < .50}
    return matched, fp, duplicates, localization


def evaluate(rows, probs, method, parameters, cuts):
    selected, per_image = [], []
    totals = dict.fromkeys(("tp", "fp", "fn", "background_fp", "positive_fp", "duplicate_fp",
                            "positive_empty", "background_with_prediction", "tp_gain", "tp_loss",
                            "fp_gain", "fp_removal", "background_fp_gain", "background_fp_removal",
                            "localization_fn", "localization_fn_gain", "localization_fn_removal",
                            "low_score_tp", "low_score_gt_rescued", "added_candidates", "removed_candidates",
                            "reordered_images", "duplicate_fp_gain", "duplicate_fp_removal"), 0)
    size = {name: dict(gt=0, tp=0, gain=0, loss=0) for name in SIZES}
    with work_progress(f"Holdout {method}", len(rows), unit="image") as advance:
        for row in rows:
            gt, saved = row["gt"], row["predictions"]
            baseline = accepted(saved, 0, "D0", {"t": .10})
            kept = accepted(saved, probs[row["patientId"]], method, parameters)
            old, old_fp, old_duplicate, old_loc = diagnose(baseline, gt)
            new, fp, duplicate, loc = diagnose(kept, gt)
            gains, losses = new.keys() - old.keys(), old.keys() - new.keys()
            old_candidate, candidate = {i for i, _ in baseline}, {i for i, _ in kept}
            totals["tp"] += len(new)
            totals["fp"] += len(fp)
            totals["fn"] += len(gt) - len(new)
            totals["background_fp"] += len(fp) if not gt else 0
            totals["positive_fp"] += len(fp) if gt else 0
            totals["duplicate_fp"] += len(duplicate)
            totals["duplicate_fp_gain"] += len(duplicate - old_duplicate)
            totals["duplicate_fp_removal"] += len(old_duplicate - duplicate)
            totals["positive_empty"] += bool(gt) and not kept
            totals["background_with_prediction"] += not gt and bool(kept)
            totals["tp_gain"] += len(gains)
            totals["tp_loss"] += len(losses)
            totals["fp_gain"] += len(fp - old_fp)
            totals["fp_removal"] += len(old_fp - fp)
            totals["background_fp_gain"] += len(fp - old_fp) if not gt else 0
            totals["background_fp_removal"] += len(old_fp - fp) if not gt else 0
            totals["localization_fn"] += len(loc)
            totals["localization_fn_gain"] += len(loc - old_loc)
            totals["localization_fn_removal"] += len(old_loc - loc)
            totals["low_score_tp"] += sum(saved[i][0] <= .10 for i in new.values())
            totals["low_score_gt_rescued"] += sum(saved[new[g]][0] <= .10 for g in gains)
            totals["added_candidates"] += len(candidate - old_candidate)
            totals["removed_candidates"] += len(old_candidate - candidate)
            totals["reordered_images"] += (
                [i for i, _ in sorted(kept, key=lambda pair: -pair[1][0])]
                != sorted(candidate, key=lambda i: (-saved[i][0], i)))
            for g, box in enumerate(gt):
                cell = size[SIZES[size_index(box, cuts)]]
                cell["gt"] += 1
                cell["tp"] += g in new
                cell["gain"] += g in gains
                cell["loss"] += g in losses
            selected.append({**row, "predictions": [box for _, box in kept]})
            predictions = [(box[0], box[2:]) for _, box in kept]
            values = [image_precision(predictions, gt, threshold) for threshold in IOU_THRESHOLDS]
            per_image.append({"id": row["patientId"], "group": row["group"], "kept": kept,
                              "gt_match": sorted(new.items()), "fp": sorted(fp), "duplicate": sorted(duplicate),
                              "localization_fn": sorted(loc),
                              "ap_sum": sum(x for x in values if x is not None) / len(values),
                              "eligible": values[0] is not None})
            advance()
    report = score(selected, 0)
    tp, fp, fn = (totals[k] for k in ("tp", "fp", "fn"))
    recall = tp/(tp+fn)
    for cell in size.values():
        cell["recall"] = cell["tp"]/cell["gt"] if cell["gt"] else None
    return {"ap": report["mean_image_ap"], "ap_by_iou": report["mean_image_precision_by_iou"],
            **totals, "net_tp": totals["tp_gain"]-totals["tp_loss"], "recall": recall,
            "precision": tp/(tp+fp) if tp+fp else 0, "f1": 2*tp/(2*tp+fp+fn),
            "background_fp_per_image": totals["background_fp"]/sum(not row["gt"] for row in rows),
            "recall_floor_pass": recall >= MIN_RECALL, "boxes": tp+fp, "scored_images": report["scored_images"],
            "by_size": size}, per_image


def paired_draws(items, draws, seed, advance, *, state=None, previous=None, checkpoint=None):
    import numpy as np

    ids = [r["id"] for r in items["D0"]]
    groups = [r["group"] for r in items["D0"]]
    if len(set(ids)) != len(ids) or any(
            [(r["id"], r["group"]) for r in part] != list(zip(ids, groups)) for part in items.values()):
        raise ValueError("Paired image inventories differ")
    data = np.asarray([[(r["ap_sum"], r["eligible"]) for r in items[m]] for m in METHODS]).transpose(1, 0, 2)
    strata = [data[[i for i in sorted(range(len(ids)), key=ids.__getitem__) if groups[i] == group]]
              for group in sorted(set(groups))]
    rng = np.random.default_rng(seed)
    if state is not None:
        rng.bit_generator.state = state
    effects = list(previous or [])
    started = perf_counter()
    initial = len(effects)
    for i in range(initial, draws):
        sums = sum(s[rng.integers(len(s), size=len(s))].sum(axis=0) for s in strata)
        if (sums[:, 1] == 0).any():
            raise ValueError("Bootstrap draw has no eligible scoring images")
        ap = sums[:, 0] / sums[:, 1]
        effects.append((ap[1:] - ap[0]).tolist() + [float(ap[4]-ap[1])])
        if (i+1) % BATCH == 0 or i+1 == draws:
            if checkpoint:
                checkpoint({"rng": rng.bit_generator.state, "effects": effects})
            elapsed = perf_counter()-started
            event(f"[Bootstrap] {i+1}/{draws} | elapsed {elapsed:.2f}s | ETA "
                  f"{elapsed/(i+1-initial)*(draws-i-1):.2f}s")
            advance(draws=f"{i+1}/{draws}")
    return np.asarray(effects)


def saved_or_run(path, key, build):
    if path.exists():
        envelope = json.loads(path.read_bytes())
        data = envelope["data"]
        if envelope["key"] != key or envelope["sha256"] != digest(data):
            raise ValueError(f"Invalid checkpoint: {path.name}")
        event(f"[Holdout] Verified and reused {path.name}")
        return data
    data = build()
    write_json(path, {"key": key, "sha256": digest(data), "data": data})
    return data


def run(args):
    started, cpu = perf_counter(), process_time()
    with stage("E5-D frozen-source preflight"):
        rows, probs, selection, cuts, expected, authority, provenance = load_frozen(
            args.archive, args.receipt, args.split, args.classifier_zip)
        if (selection["primary_fusion"]["method"] != "F3"
                or selection["primary_comparisons"] != ["primary_fusion_minus_D0", "primary_fusion_minus_D1"]
                or selection["arms"]["D0"]["parameters"] != selection["arms"]["D1"]["parameters"]):
            raise ValueError("Approved comparisons differ")
    root = args.output
    identity = {"authority": authority, "sources": provenance, "implementation_sha256": sha256(Path(__file__)),
                "approved_commit": APPROVED, "selection": selection, "partition": "holdout",
                "draws": DRAWS, "seed": SEED, "batch": BATCH, "python": platform.python_version()}
    key = digest(identity)
    reports, items = {}, {}
    with run_log(root / "logs"), stage("E5-D frozen methods"), work_progress("Frozen methods", len(METHODS), unit="method") as advance:
        for i, method in enumerate(METHODS, 1):
            begin = perf_counter()
            event(f"[Holdout] {i}/5 {method} {selection['arms'][method]['parameters']}")

            def calculate():
                params = selection["arms"][method]["parameters"]
                if method == "D1":
                    if any(accepted(row["predictions"], probs[row["patientId"]], method, params) !=
                           [tuple((ix, box)) for ix, box in r["kept"]]
                           for row, r in zip(rows, items["D0"], strict=True)):
                        raise ValueError("D1 scored candidates or order differ from D0")
                    return {"report": reports["D0"], "images": items["D0"], "seconds": perf_counter()-begin}
                report, images = evaluate(rows, probs, method, params, cuts)
                return {"report": report, "images": images, "seconds": perf_counter()-begin}

            data = saved_or_run(root / f"{method}.json", key, calculate)
            reports[method], items[method] = data["report"], data["images"]
            if method == "D0":
                d0 = reports[method]
                if any(d0[k] != expected[k] for k in expected if k != "by_size") or any(
                        {k: d0["by_size"][s][k] for k in expected["by_size"][s]} != expected["by_size"][s]
                        for s in SIZES):
                    raise ValueError("D0 failed S2 Holdout parity; no fusion evaluation allowed")
            if method == "D1" and (reports["D0"] != reports["D1"] or items["D0"] != items["D1"]):
                raise ValueError("D0 and D1 differ")
            reports[method] = {**reports[method], "seconds": data["seconds"]}
            # Exclude operation timings from D0/D1 statistical equality.
            if method == "D0":
                reports["D0"].pop("seconds")
                d0_seconds = data["seconds"]
            event(f"[Holdout] {method} | AP={reports[method]['ap']:.12f} | "
                  f"R={reports[method]['recall']:.9f} P={reports[method]['precision']:.9f} "
                  f"| TP/FP/FN={reports[method]['tp']}/{reports[method]['fp']}/{reports[method]['fn']} "
                  f"| {data['seconds']:.3f}s | ETA {remaining_time([(perf_counter()-started)/i], 5-i):.1f}s")
            advance(method=method)
    reports["D0"]["seconds"] = d0_seconds
    import numpy as np

    state_path = root / "bootstrap_checkpoint.json"
    bs_key = digest([key, *[sha256(root/f"{m}.json") for m in METHODS]])
    previous, rng = [], None
    if state_path.exists():
        st = json.loads(state_path.read_bytes())
        if st["key"] != bs_key or st["sha256"] != digest(st["data"]):
            raise ValueError("Bootstrap checkpoint hash or source differs")
        previous, rng = st["data"]["effects"], st["data"]["rng"]

    def save_batch(data):
        write_json(state_path, {"key": bs_key, "sha256": digest(data), "data": data})

    with run_log(root / "logs"), stage("E5-D paired Bootstrap"), work_progress(
            "Bootstrap", (DRAWS-len(previous)+BATCH-1)//BATCH, unit="batch") as progress:
        effects = paired_draws(items, DRAWS, SEED, progress, state=rng, previous=previous, checkpoint=save_batch)
    if not np.array_equal(effects[:, 3], effects[:, 4]) or np.count_nonzero(effects[:, 0]):
        raise ValueError("D0/D1 bootstrap equivalence failed")
    bounds = np.quantile(effects, [.025, .975, .0125, .9875], axis=0, method="linear")
    pairs = [(m, "D0") for m in METHODS[1:]] + [("F3", "D1")]
    intervals = {}
    for i, (m, ref) in enumerate(pairs):
        intervals[f"{m}_minus_{ref}"] = {"delta": reports[m]["ap"]-reports[ref]["ap"],
                                         "ci95": bounds[:2, i].tolist(),
                                         "ci97_5": bounds[2:, i].tolist(),
                                         "primary": m == "F3"}
    try:
        import psutil
        peak = getattr(psutil.Process().memory_info(), "peak_wset", None)
    except (ImportError, OSError):
        peak = None
    result = {**identity, "holdout_images": len(rows), "d0_d1_equivalent": True,
              "models": reports, "intervals": intervals, "elapsed_seconds": perf_counter()-started,
              "cpu_seconds": process_time()-cpu, "peak_working_set_bytes": peak}
    with stage("Save and verify Holdout summary"):
        path = root / "summary.json"
        write_json(path, result)
        if json.loads(path.read_bytes()) != result:
            raise ValueError("Summary write verification failed")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("archive", "receipt", "split", "classifier-zip", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    result = run(args)
    event(f"Holdout complete: {result['holdout_images']} images, {DRAWS} draws")


if __name__ == "__main__":
    main()
