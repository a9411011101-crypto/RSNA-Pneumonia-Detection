"""Bounded refinement and one frozen Holdout comparison for the E1 pilot."""
import argparse
import math
from collections import defaultdict
from pathlib import Path
from time import perf_counter, process_time

from .analysis import publish_receipt, read_json, verified_receipt
from .dataset import sha256, write_json
from .e5_fusion import digest, inputs
from .e5_holdout import load_frozen, saved_or_run
from .e7_round1 import apply_rule, calculate, go
from .progress import work_progress
from .rsna_ap import IOU_THRESHOLDS, image_precision


GRID = [{"name": f"refined-{iou}", "suppression": iou, "rescue": None}
        for iou in (.655, .660, .665, .670, .675, .680, .685, .690, .695)]
DRAWS = 20000
SEED = 42
BASELINE = {"name": "E1", "suppression": None, "rescue": None}


def refine(args):
    if not verified_receipt(args.first, "manifest.json", required=["summary.json"]):
        raise ValueError("Initial Round 1 result is not verified")
    prior = read_json(args.first / "summary.json")
    rows, probs, allowed, source = inputs(args.archive, args.upper, args.split, args.classifier)
    first = prior["protocol"]
    if (first["partition"] != "calibration"
            or any(first["sources"][k] != v for k, v in source.items())):
        raise ValueError("Refinement sources differ from Round 1")
    cuts = first["gt_size_cutoffs"]
    initial = prior["calibration"][0]["metrics"]
    protocol = {"initial_summary_sha256": sha256(args.first / "summary.json"),
                "sources": source, "grid": GRID, "partition": "calibration",
                "basis": "0.65 overlap suppression raised AP but narrowly failed Recall; higher IoU is less aggressive",
                "implementation_sha256": sha256(Path(__file__)),
                "rule_sha256": sha256(Path(__file__).with_name("e7_round1.py")),
                "primary_comparison": "selected-minus-E1", "draws": DRAWS, "seed": SEED,
                "interval": "paired patient stratified percentile 95%; one primary comparison"}
    key = digest(protocol)
    saved_or_run(args.output / "refinement_protocol.json", key, lambda: protocol)
    records = []
    with work_progress("Calibration refinement", len(GRID), unit="policy") as advance:
        for i, cfg in enumerate(GRID):
            def build():
                start = perf_counter()
                result = calculate(rows, probs, allowed, cuts, cfg)
                return {"policy": cfg, "metrics": result, "go": go(result, initial),
                        "seconds": perf_counter()-start}
            record = saved_or_run(args.output / f"refinement-{i:02d}.json", key, build)
            records.append(record)
            advance(policy=cfg["name"], ap=f"{record['metrics']['ap']:.6f}")
    ranked = sorted((r for r in records if r["go"]), key=lambda r: (
        -r["metrics"]["ap"], r["metrics"]["background_fp"], -r["metrics"]["by_size"]["Small"]["tp"],
        GRID.index(r["policy"])))
    best = ranked[0] if ranked else None
    report = {"protocol": protocol, "baseline": initial, "settings": records, "selected": best}
    path = args.output / "refinement.json"
    saved_or_run(path, key, lambda: report)
    saved_or_run(args.output / "freeze.json", key, lambda: {
        "policy": best["policy"] if best else None,
        "selection_sha256": sha256(path), "protocol": protocol})
    return report


def verify_freeze(root):
    selection_path = root / "refinement.json"
    freeze = read_json(root / "freeze.json")
    selection = read_json(selection_path)
    protocol = freeze["data"]["protocol"]
    if (freeze["key"] != digest(protocol) or freeze["sha256"] != digest(freeze["data"])
            or selection["key"] != freeze["key"] or selection["sha256"] != digest(selection["data"])
            or selection["data"]["protocol"] != protocol
            or freeze["data"]["selection_sha256"] != sha256(selection_path)
            or protocol["implementation_sha256"] != sha256(Path(__file__))
            or protocol["rule_sha256"] != sha256(Path(__file__).with_name("e7_round1.py"))
            or protocol["partition"] != "calibration"):
        raise ValueError("Freeze or implementation verification failed")
    best = selection["data"]["selected"]
    if (not best or not best["go"] or best["policy"] != freeze["data"]["policy"]
            or best["policy"] not in GRID):
        raise ValueError("No eligible frozen candidate")
    return freeze["data"], selection["data"]


def bootstrap(rows, probs, config, path, freeze_sha, draws=DRAWS):
    import numpy as np

    groups = defaultdict(list)
    for row in sorted(rows, key=lambda r: r["patientId"]):
        p = probs[row["patientId"]]
        values = []
        for policy in (BASELINE, config):
            boxes = [(b[0], b[2:]) for _, b in apply_rule(row["predictions"], p, policy)]
            ap = [image_precision(boxes, row["gt"], t) for t in IOU_THRESHOLDS]
            values.append((sum(v for v in ap if v is not None)/len(ap), ap[0] is not None))
        groups[row["group"]].append(values)
    arrays = [np.asarray(groups[k]) for k in sorted(groups)]
    rng = np.random.default_rng(SEED)
    effects = []
    key = digest({"freeze": freeze_sha, "draws": draws, "seed": SEED})
    if path.exists():
        checkpoint = read_json(path)
        if checkpoint["key"] != key or checkpoint["sha256"] != digest(checkpoint["data"]):
            raise ValueError("Bootstrap progress receipt differs")
        state = checkpoint["data"]
        effects = state["effects"]
        rng.bit_generator.state = state["rng"]
    with work_progress("Holdout paired bootstrap", draws, unit="draw") as advance:
        for _ in effects:
            advance()
        for i in range(len(effects), draws):
            counts = sum(a[rng.integers(len(a), size=len(a))].sum(axis=0) for a in arrays)
            if (counts[:, 1] == 0).any():
                raise ValueError("Bootstrap has no eligible scoring images")
            scores = counts[:, 0]/counts[:, 1]
            effects.append(float(scores[1]-scores[0]))
            if (i+1) % 1000 == 0 or i+1 == draws:
                state = {"effects": effects, "rng": rng.bit_generator.state}
                write_json(path, {"key": key, "data": state, "sha256": digest(state)})
            advance()
    return {"draws": draws, "seed": SEED, "percentile_ci_95": np.quantile(effects, [.025, .975]).tolist()}


def confirm(args):
    start, cpu = perf_counter(), process_time()
    freeze, selection = verify_freeze(args.output)
    protocol, cfg = freeze["protocol"], freeze["policy"]
    rows, probs, _, cuts, expected, _, sources = load_frozen(
        args.archive, args.upper, args.split, args.classifier)
    if sources != protocol["sources"]:
        raise ValueError("Holdout does not share the frozen sources")
    allowed = {r["patientId"] for r in rows}
    base = calculate(rows, probs, allowed, cuts, BASELINE)
    if not math.isclose(base["ap"], expected["ap"], rel_tol=0, abs_tol=1e-12):
        raise ValueError("E1 Holdout baseline differs")
    selected = calculate(rows, probs, allowed, cuts, cfg)
    freeze_sha = sha256(args.output / "freeze.json")
    ci = bootstrap(rows, probs, cfg, args.output / "bootstrap-progress.json", freeze_sha)
    ci["delta_ap"] = selected["ap"]-base["ap"]
    if go(selected, base):
        grade = "A" if ci["percentile_ci_95"][0] > 0 else "B"
    else:
        grade = "C" if (selected["background_fp"] < base["background_fp"] or
                        selected["by_size"]["Small"]["tp"] > base["by_size"]["Small"]["tp"]) else "D"
    report = {"run_id": "e7-round1-e1-refinement-v1", "protocol": protocol, "freeze_sha256": freeze_sha,
              "selection": selection, "holdout": {"baseline": base, "selected": selected, "bootstrap": ci,
                                                   "grade": grade, "go": go(selected, base)},
              "wall_seconds": perf_counter()-start, "cpu_seconds": process_time()-cpu}
    path = args.output / "holdout.json"
    write_json(path, report)
    publish_receipt(args.output, "holdout-manifest.json", [path, args.output / "freeze.json"],
                    {"freeze_sha256": freeze_sha})
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=("refine", "confirm"))
    for flag in ("archive", "upper", "split", "classifier", "first", "output"):
        parser.add_argument("--" + flag, type=Path, required=True)
    args = parser.parse_args()
    (refine if args.phase == "refine" else confirm)(args)
