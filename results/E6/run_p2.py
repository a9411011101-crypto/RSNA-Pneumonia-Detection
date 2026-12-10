"""Run the fixed E6 P2 Calibration comparison."""
import argparse
from collections import Counter, defaultdict
import json
import math
from pathlib import Path
from time import perf_counter

from results.E6.run_p1 import (
    HERE, RESULTS, bootstrap, classify, frozen, judge, load_e1, load_e2, max_iou,
    metrics, np, oracle_output, overlap, read, sha, trace, transitions, work_progress, write,
)

NAMES = ("A", "confidence_control", "P2")
RULE = {"donor_gt": .10, "support_gt": .10, "area_le": 46255.3333,
        "A_iou_lt": .20, "full_E1_iou_lt": .50, "mutual_iou_ge": .50, "max_added": 1}


def load_e4(folder, rows):
    expected = read(HERE / "summary.json")["protocol"]["sources"]
    raw = (folder / "predictions.jsonl").read_bytes()
    manifest = (folder / "predictions_manifest.json").read_bytes()
    source = {"predictions_sha256": sha(raw), "manifest_sha256": sha(manifest),
              "checkpoint_sha256": expected["e4_h_checkpoint_sha256"]}
    if any(value != expected["e4_h_" + name] for name, value in source.items()):
        raise ValueError("E4-H source differs from formal E7 receipt")
    allowed = {row["patientId"]: row for row in rows}
    kept = {}
    for line in raw.splitlines():
        # patientId is the first JSON field. Filter membership before decoding GT or boxes.
        field, _, _ = line.partition(b",")
        pid = json.loads(field + b"}")["patientId"]
        if pid not in allowed:
            continue
        row = json.loads(line)
        ref = allowed[pid]
        if pid in kept or row["group"] != ref["group"] or row["gt"] != ref["gt"]:
            raise ValueError("E4-H Calibration membership, GT or group differs")
        for box in row["predictions"]:
            if (len(box) != 6 or not all(map(math.isfinite, box)) or
                not (.001 <= box[0] <= 1 and box[1] == 0 and
                     0 <= box[2] < box[2]+box[4] <= 1024 and
                     0 <= box[3] < box[3]+box[5] <= 1024)):
                raise ValueError("Invalid E4-H box")
        kept[pid] = row
    if kept.keys() != allowed.keys():
        raise ValueError("Incomplete E4-H Calibration membership")
    return [kept[row["patientId"]] for row in rows], source


def select(raw, donors, support, base):
    pool = [(i,b) for i,b in enumerate(donors)
            if b[0] > RULE["donor_gt"] and b[4]*b[5] <= RULE["area_le"]
            and max_iou(b,(p for _,p in base)) < RULE["A_iou_lt"]
            and max_iou(b,raw) < RULE["full_E1_iou_lt"]]
    corroborators = [b for b in support if b[0] > RULE["support_gt"]]
    if not pool or not corroborators:
        return None, None
    iou = np.array([[overlap(b[2:],p[2:]) for p in corroborators] for _,b in pool])
    reciprocal = iou.argmax(axis=0)
    eligible = [(iou[i,j],pool[i]) for i,j in enumerate(iou.argmax(axis=1))
                if reciprocal[j] == i and iou[i,j] >= RULE["mutual_iou_ge"]]
    if not eligible:
        return None, None
    return (max(eligible,key=lambda item:(item[0],item[1][1][0],-item[1][0]))[1],
            max(pool,key=lambda item:(item[1][0],-item[0])))


def run(args):
    start = perf_counter()
    if args.output.exists():
        raise FileExistsError(args.output)
    with work_progress("E6 P2 fixed experiment", 5, unit="stage") as step:
        plan, policies = frozen()
        rows, source = load_e1(args.archive, args.split)
        donors, _, e2 = load_e2(args.archive, rows)
        fourth, e4 = load_e4(args.e4, rows)
        cuts = read(HERE.parent/"round1/calibration.json")["protocol"]["gt_size_cutoffs"]
        step()
        arms = {name:[] for name in NAMES}
        counts, changes, attribution = Counter(), defaultdict(Counter), defaultdict(Counter)
        with work_progress("Fixed rescue selection",len(rows),unit="image") as tick:
            for row, second, donor in zip(rows,donors,fourth,strict=True):
                raw, gt = row["predictions"], row["gt"]
                base,_ = trace(raw,policies["A"])
                p2, control = select(raw,donor["predictions"],second["predictions"],base)
                counts["interventions"] += p2 is not None
                counts["different_boxes"] += p2 != control
                old, _ = classify(base,gt)
                arms["A"].append(base)
                hits = {}
                for name, item in (("P2",p2),("confidence_control",control)):
                    out = oracle_output(base, [(item[0]+300,item[1])] if item else [],set())
                    arms[name].append(out)
                    matched, kinds = classify(out,gt)
                    hits[name] = matched
                    transitions(old,matched,gt,cuts,changes[name+"_vs_A"])
                    if item:
                        attribution[name][kinds[item[0]+300]] += 1
                transitions(hits["confidence_control"],hits["P2"],gt,cuts,changes["P2_vs_control"])
                tick()
        step()
        reports = {k:metrics(rows,v,policies["A"],cuts,k) for k,v in arms.items()}
        historical = read(RESULTS/"E6/phase1-summary.json")["reports"]["A"]
        if reports["A"] != historical:
            raise ValueError("A metrics differ from Phase 1")
        step()
        intervals = bootstrap(rows,arms,NAMES)
        step()
        def policy_record(arm):
            return {**arm,"by_size":arm["size"],"background_fp":arm["fp_types"]["Background"],
                    "duplicate_fp":arm["fp_types"]["Duplicate"]}
        b, c, p = (policy_record(reports[k]) for k in NAMES)
        policy = judge(p,b,read(HERE/"e1-transfer-protocol.json"))
        change = changes["P2_vs_control"]
        control_pass = change["Small_gain"] > change["Small_loss"] and p["background_fp"] <= c["background_fp"]
        deltas = {"P2_vs_A":p["ap"]-b["ap"],"P2_vs_control":p["ap"]-c["ap"],
                  "control_vs_A":c["ap"]-b["ap"]}
        deploy = control_pass and policy.startswith(("Go","Conditional Go"))
        verdict = policy if deploy else ("Research Value" if policy != "No-Go" or
                                          changes["P2_vs_A"]["gain"] > 0 else "No-Go")
        write(args.output,{"run_id":"e6-p2-calibration-v1","partition":"Calibration",
                            "images":len(rows),"proposal_commit":"b43db99e812cdded0be635a38a9ae581c907520b",
                            "rule":RULE,"A_policy":policies["A"],"size_cutoffs":cuts,
                            "source":source,"E2_source":e2,"E4_source":e4,"freeze_sha256":plan["freeze_sha256"],
                            "a_parity":True,"reports":reports,"transitions":changes,
                            "donor_attribution":attribution,"counts":counts,
                            "bootstrap":{"draws":20000,"seed":42,"intervals":intervals},
                            "delta_ap":deltas,"policy":policy,"control_pass":control_pass,
                            "deployment_gate_pass":deploy,"verdict":verdict,
                            "wall_seconds":perf_counter()-start})
        step()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("archive","split","e4","output"):
        parser.add_argument("--"+name,type=Path,required=True)
    run(parser.parse_args())
