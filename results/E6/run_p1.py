"""Run only the preregistered E6 P1 Calibration arms."""
import argparse
from collections import Counter, defaultdict
from pathlib import Path
from time import perf_counter
from zipfile import ZipFile

import numpy as np

from results.E6.phase1 import load_e2, max_iou, read, transitions
from results.E7.round2.e1_transfer import judge, write
from results.E7.round2.e1_transfer_complement import classify, metrics, oracle_output, trace
from results.E7.round2.soft_nms_dual import HERE, RESULTS, frozen, sha
from src.progress import work_progress
from src.rsna_ap import IOU_THRESHOLDS, image_precision
from src.rsna_reference import overlap

NAMES = ("B", "confidence_control", "P1")
RULE = {"donor_gt": .10, "weak_gt": .05, "weak_le": .10, "B_iou_lt": .20,
        "mutual_iou_ge": .50, "max_added": 1}


def select(raw, donors, base):
    weak = [(i, b) for i, b in enumerate(raw) if .05 < b[0] <= .10]
    pool = [(i, b) for i, b in enumerate(donors)
            if b[0] > .10 and max_iou(b, (p for _, p in base)) < .20]
    if not weak or not pool:
        return None, None
    iou = np.array([[overlap(b[2:], w[2:]) for _, w in weak] for _, b in pool])
    reverse = iou.argmax(axis=0)
    eligible = [(iou[i, j], pool[i]) for i, j in enumerate(iou.argmax(axis=1))
                if reverse[j] == i and iou[i, j] >= .50]
    if not eligible:
        return None, None
    return (max(eligible, key=lambda item: (item[0], item[1][1][0], -item[1][0]))[1],
            max(pool, key=lambda item: (item[1][0], -item[0])))


def load_e1(archive, split):
    raw = split.read_bytes()
    members = read(split)
    cal, hold = members["calibration"], members["held_out"]
    freeze = read(HERE / "soft_nms_score_freeze.json")["source"]
    manifest = RESULTS / "E3/phase2/manifest.json"
    if ((len(cal), len(hold), len(set(cal + hold))) != (2668, 2669, 5337)
        or sha(raw) != freeze["phase1_split_sha256"]
        or sha(manifest.read_bytes()) != freeze["e3_manifest_sha256"]):
        raise ValueError("Fixed split or E3 manifest differs")
    settings = read(manifest)["settings"]
    with ZipFile(archive) as z:
        suffix = "runs/e3_nms_phase2_v1/calibration/E1/nms_0.70/config.json"
        config, = (n for n in z.namelist() if n.endswith(suffix))
        prefix = config.removesuffix("config.json")
        names = [prefix+n for n in ("config.json", "predictions_manifest.json", "predictions.jsonl")]
        if any(z.namelist().count(n) != 1 for n in names):
            raise ValueError("Duplicate or missing E1 members")
        import json
        config, receipt, payload = (z.read(n) for n in names)
        config, receipt = json.loads(config), json.loads(receipt)
    expected = {"run":settings,"model":"E1","phase":"calibration","nms_iou":.70,
                "ordered_ids_sha256":sha("\n".join(cal).encode())}
    entry = receipt["files"]["predictions.jsonl"]
    if (config != expected or receipt["settings"] != expected
        or sha(payload) != entry["sha256"] or len(payload) != entry["bytes"]
        or sha(payload) != freeze["calibration_input_sha256"]
        or (settings["floor"],settings["max_det"],settings["image_size"]) != (.001,300,512)):
        raise ValueError("E1 contract differs")
    rows = [json.loads(line) for line in payload.splitlines()]
    if [r["patientId"] for r in rows] != cal:
        raise ValueError("E1 Calibration order differs")
    return rows, {"split":sha(raw), "E1_predictions":sha(payload),
                  "E1_checkpoint":settings["models"]["E1"]["best_sha256"]}


def bootstrap(rows, arms, names=NAMES, *, checkpoint=None, binding=None):
    groups = defaultdict(list)
    with work_progress("Compute paired bootstrap inputs", len(rows), unit="image") as tick:
        for i in sorted(range(len(rows)), key=lambda i: rows[i]["patientId"]):
            row = rows[i]
            values = []
            for name in names:
                boxes = [(b[0], b[2:]) for _, b in arms[name][i]]
                ap = [image_precision(boxes, row["gt"], t) for t in IOU_THRESHOLDS]
                values.append((sum(a for a in ap if a is not None)/len(ap), ap[0] is not None))
            groups[row["group"]].append(values)
            tick()
    arrays = [np.asarray(groups[g]) for g in sorted(groups)]
    rng = np.random.default_rng(42)
    effects = []
    from src.dataset import write_json
    from src.leaderboard_batch import digest
    contract = {"source": binding, "seed": 42, "draws": 20000, "numpy": np.__version__}
    if checkpoint is not None and checkpoint.exists():
        state = read(checkpoint)
        payload = state["payload"]
        if (state["sha256"] != digest(payload) or payload["contract"] != contract
                or not 0 <= payload["done"] == len(payload["effects"]) <= 20000):
            raise ValueError("Bootstrap checkpoint integrity or source differs")
        effects = payload["effects"]
        rng.bit_generator.state = payload["rng"]
    print(f"Bootstrap verified on entry: {len(effects)}/20000 draws", flush=True)
    with work_progress("Stratified paired bootstrap remaining", 20000-len(effects), unit="draw") as tick:
        for draw in range(len(effects), 20000):
            total = sum(a[rng.integers(len(a), size=len(a))].sum(axis=0) for a in arrays)
            b, control, p1 = total[:, 0]/total[:, 1]
            effects.append((p1-b, p1-control, control-b))
            if checkpoint is not None and (draw+1) % 500 == 0:
                payload = {"contract": contract, "done": draw+1, "effects": effects,
                           "rng": rng.bit_generator.state}
                write_json(checkpoint, {"payload": payload, "sha256": digest(payload)})
            tick()
    return {key: dict(ci95=np.quantile(series,[.025,.975]).tolist(),
                      ci97_5=np.quantile(series,[.0125,.9875]).tolist())
            for key,series in zip((f"{names[2]}_vs_{names[0]}",f"{names[2]}_vs_control",f"control_vs_{names[0]}"),zip(*effects),strict=True)}


def run(args):
    start = perf_counter()
    if args.output.exists():
        raise FileExistsError(args.output)
    with work_progress("E6 P1 fixed experiment", 5, unit="stage") as step:
        plan, policies = frozen()
        rows, source = load_e1(args.archive, args.split)
        donors, _, e2 = load_e2(args.archive, rows)
        cuts = read(HERE.parent/"round1/calibration.json")["protocol"]["gt_size_cutoffs"]
        step()
        arms = {name:[] for name in NAMES}
        counts, changes, attribution = Counter(), defaultdict(Counter), defaultdict(Counter)
        with work_progress("Fixed rescue selection",len(rows),unit="image") as tick:
            for row, donor in zip(rows,donors,strict=True):
                raw, gt = row["predictions"], row["gt"]
                base,_ = trace(raw,policies["B"])
                p1, control = select(raw,donor["predictions"],base)
                counts["interventions"] += p1 is not None
                counts["different_boxes"] += p1 != control
                old, _ = classify(base,gt)
                arms["B"].append(base)
                hits = {}
                for name, item in (("P1",p1),("confidence_control",control)):
                    out = oracle_output(base, [(item[0]+300,item[1])] if item else [],set())
                    arms[name].append(out)
                    matched, kinds = classify(out,gt)
                    hits[name] = matched
                    transitions(old,matched,gt,cuts,changes[name+"_vs_B"])
                    if item:
                        attribution[name][kinds[item[0]+300]] += 1
                transitions(hits["confidence_control"],hits["P1"],gt,cuts,changes["P1_vs_control"])
                tick()
        step()
        reports = {k:metrics(rows,v,policies["B"],cuts,k) for k,v in arms.items()}
        historical = read(RESULTS/"E6/phase1-summary.json")["reports"]["B"]
        if reports["B"] != historical:
            raise ValueError("B metrics differ from Phase 1")
        step()
        intervals = bootstrap(rows,arms)
        step()
        def policy_record(arm):
            return {**arm,"by_size":arm["size"],"background_fp":arm["fp_types"]["Background"],
                    "duplicate_fp":arm["fp_types"]["Duplicate"]}
        b, c, p = (policy_record(reports[k]) for k in NAMES)
        policy = judge(p,b,read(HERE/"e1-transfer-protocol.json"))
        change = changes["P1_vs_control"]
        control_pass = change["gain"] > change["loss"] and p["background_fp"] <= c["background_fp"]
        deltas = {"P1_vs_B":p["ap"]-b["ap"],"P1_vs_control":p["ap"]-c["ap"],
                  "control_vs_B":c["ap"]-b["ap"]}
        deploy = control_pass and deltas["P1_vs_B"] >= .005
        verdict = policy if deploy else ("Research Value" if policy != "No-Go" or
                                          changes["P1_vs_B"]["gain"] > 0 else "No-Go")
        write(args.output,{"run_id":"e6-p1-calibration-v1","partition":"Calibration",
                            "images":len(rows),"proposal_commit":"b43db99e812cdded0be635a38a9ae581c907520b",
                            "rule":RULE,"B_policy":policies["B"],"size_cutoffs":cuts,
                            "source":source,"E2_source":e2,"freeze_sha256":plan["freeze_sha256"],
                            "b_parity":True,"reports":reports,"transitions":changes,
                            "donor_attribution":attribution,"counts":counts,
                            "bootstrap":{"draws":20000,"seed":42,"intervals":intervals},
                            "delta_ap":deltas,"policy":policy,"control_pass":control_pass,
                            "deployment_gate_pass":deploy,"verdict":verdict,
                            "wall_seconds":perf_counter()-start})
        step()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("archive","split","output"):
        parser.add_argument("--"+name,type=Path,required=True)
    run(parser.parse_args())
