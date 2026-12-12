"""Evaluate the frozen P1 on the fixed E3 Holdout."""
import argparse
from collections import Counter, defaultdict
from pathlib import Path
from time import perf_counter
from zipfile import ZipFile
import json

from results.E6.run_p1 import (HERE, NAMES, RESULTS, bootstrap, classify, frozen, metrics,
                               oracle_output, read, select, sha, trace, transitions, write)
from results.E7.round2.soft_nms_dual import load_holdout
from src.progress import work_progress


def run(args):
    start = perf_counter()
    target = RESULTS / "E6/p1-external-freeze.json"
    freeze = read(target)
    if args.output.exists() or sha((RESULTS/"E6/run_p1.py").read_bytes()) != freeze["selection_source_sha256"]:
        raise ValueError("Existing output or P1 implementation mismatch")
    _, policies = frozen()
    if policies["B"] != freeze["B_policy"]:
        raise ValueError("B policy differs from Freeze")
    rows, source = load_holdout(args)
    prefix = "runs/e3_nms_phase2_v1/held_out/E2/nms_0.70/"
    with ZipFile(args.archive) as z:
        config, receipt, raw = (z.read(prefix+n) for n in
                                ("config.json","predictions_manifest.json","predictions.jsonl"))
    receipt = json.loads(receipt)
    settings = read(RESULTS/"E3/phase2/manifest.json")["settings"]
    expected = {"run":settings,"model":"E2","phase":"held_out","nms_iou":.70,
                "ordered_ids_sha256":sha("\n".join(r["patientId"] for r in rows).encode())}
    entry = receipt["files"]["predictions.jsonl"]
    if (json.loads(config) != expected or receipt["settings"] != expected or
        (entry["sha256"],entry["bytes"]) != (sha(raw),len(raw)) or
        settings["models"]["E2"]["best_sha256"] != freeze["test_settings"]["checkpoint_sha256"]):
        raise ValueError("E2 Holdout provenance mismatch")
    donors = [json.loads(line) for line in raw.splitlines()]
    cuts = read(HERE.parent/"round1/calibration.json")["protocol"]["gt_size_cutoffs"]
    arms = {k:[] for k in NAMES}
    change = defaultdict(Counter)
    interventions = 0
    with work_progress("Frozen P1 Holdout",len(rows),unit="image") as tick:
        for row, donor in zip(rows,donors,strict=True):
            if any(row[k]!=donor[k] for k in ("patientId","gt","group")):
                raise ValueError("E2 Holdout alignment differs")
            gt = row["gt"]
            base,_ = trace(row["predictions"],policies["B"])
            p1, control = select(row["predictions"],donor["predictions"],base)
            interventions += p1 is not None
            matched = {}
            for name, item in zip(NAMES,(None,control,p1),strict=True):
                out = oracle_output(base,[(item[0]+300,item[1])] if item else [],set())
                arms[name].append(out)
                matched[name],_ = classify(out,gt)
                transitions(matched["B"],matched[name],gt,cuts,change[name+"_vs_B"])
            transitions(matched["confidence_control"],matched["P1"],gt,cuts,change["P1_vs_control"])
            tick()
    reports = {k:metrics(rows,v,policies["B"],cuts,k) for k,v in arms.items()}
    if abs(reports["B"]["ap"] - .225822) > .0000005:
        raise ValueError("Frozen B does not reproduce formal Holdout AP")
    write(args.output,{"run_id":"e6-p1-frozen-holdout-v1","freeze_sha256":sha(target.read_bytes()),
                       "images":len(rows),"E1":source,"E2_predictions_sha256":sha(raw),
                       "interventions":interventions,"metrics":reports,"GT_transitions":change,
                       "paired_bootstrap":bootstrap(rows,arms),"bootstrap_draws":20000,"seed":42,
                       "wall_seconds":perf_counter()-start})


if __name__ == "__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for key in ("archive","split","e1","e1-receipt","output"):
        p.add_argument("--"+key,type=Path,required=True)
    run(p.parse_args())
