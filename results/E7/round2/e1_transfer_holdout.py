"""Single frozen E1 Transfer Holdout, using the archived paired scoring protocol."""

import argparse
from collections import defaultdict
import json
from pathlib import Path
import subprocess
from time import perf_counter
from zipfile import ZipFile

import numpy as np

from src.e7_learned_quality import rescore
from src.execution_monitor import resources
from src.progress import event, work_progress
from src.rsna_ap import IOU_THRESHOLDS, image_precision
from src.s1_localization import describe
from src.s2_scaling import SIZES

from .e1_transfer import evaluate, features_and_scores, judge, write
from .soft_nms_dual import apply, frozen, load_holdout
from .soft_nms_last import HERE, sha
from .verify_quality_pilot import verify

PROTOCOL = HERE / "e1-transfer-holdout-protocol.json"


def pinned_freeze():
    raw = PROTOCOL.read_bytes()
    protocol = json.loads(raw)
    anchor = protocol["authorized_freeze_source_commit"]
    path = HERE / "e1-transfer-freeze.json"
    current = path.read_bytes()
    original = subprocess.check_output(["git","show",f"{anchor}:results/E7/round2/{path.name}"])
    if sha(current) != sha(original):
        raise ValueError("Transfer freeze identity differs from the authorized commit")
    freeze = json.loads(current)
    bound = {"summary_sha256":"e1-transfer-summary.json","protocol_sha256":"e1-transfer-protocol.json",
             "implementation_sha256":"e1_transfer.py"}
    if (freeze["weight"]!=.05 or freeze["status"]!="frozen_calibration_go_pending_holdout_authorization"
            or any(sha((HERE/name).read_bytes())!=freeze[key] for key,name in bound.items())):
        raise ValueError("Frozen Transfer contract changed")
    return protocol,freeze,sha(raw),sha(current)


def paired_ci(rows, probabilities, weight, policy, draws, seed):
    groups = defaultdict(list)
    order = sorted(range(len(rows)),key=lambda i:rows[i]["patientId"])
    with work_progress("Prepare paired image AP and denominators",len(rows),unit="image") as tick:
        for i in order:
            row = rows[i]
            boxes = row["predictions"]
            blended = rescore([[b[0],*b[2:]] for b in boxes],probabilities[i],weight)
            new = [[b[0],0,*b[1:]] for b in blended]
            values = []
            for arm in (boxes,new):
                predictions = [(box[0],box[2:]) for _,box in apply(arm,policy)]
                ap = [image_precision(predictions,row["gt"],t) for t in IOU_THRESHOLDS]
                values.extend((0.,0) if ap[0] is None else (sum(ap)/len(ap),1))
            groups[row["group"]].append(values)
            tick()
    if len(groups)!=3:
        raise ValueError("Expected the three original study strata")
    arrays = [np.asarray(groups[k]) for k in sorted(groups)]
    rng=np.random.default_rng(seed)
    effects=np.empty(draws)
    with work_progress("Stratified paired Bootstrap",draws,unit="draw") as tick:
        for i in range(draws):
            a_num,a_den,t_num,t_den=sum(a[rng.integers(len(a),size=len(a))].sum(axis=0) for a in arrays)
            if not a_den or not t_den:
                raise ValueError("Invalid Bootstrap denominator")
            effects[i]=t_num/t_den-a_num/a_den
            tick()
    return np.quantile(effects,[.025,.975]).tolist()


def run(args):
    started=perf_counter()
    if args.output.exists():
        raise FileExistsError("Holdout output already exists; do not rerun the completed evaluation")
    event(resources(args.archive.parent))
    with work_progress("Overall frozen Holdout",7,unit="stage") as tick:
        protocol,freeze,policy_hash,freeze_hash=pinned_freeze()
        a_b,arms=frozen()
        if (a_b["freeze_sha256"]!=freeze["sources"]["baseline_freeze_sha256"]
                or arms["A"]!=freeze["inference"]):
            raise ValueError("A/B freeze identity or frozen inference differs")
        pilot=verify(args.pilot,args.train_csv)
        with ZipFile(args.pilot) as z:
            model_raw=z.read("quality/full.json")
        if (pilot["zip_sha256"]!=freeze["sources"]["pilot_zip_sha256"]
                or sha(model_raw)!=freeze["sources"]["model_sha256"]
                or pilot["verdict"]!="GO_TRAIN_ONLY_TRANSFER_PROPOSAL"):
            raise ValueError("Frozen model source differs")
        tick()
        rows,source=load_holdout(args)
        if (source["checkpoint_sha256"]!=freeze["sources"]["checkpoint_sha256"]
                or source["split_sha256"]!=freeze["sources"]["phase1_split_sha256"]):
            raise ValueError("Holdout split or E1 checkpoint differs from transfer freeze")
        tick()
        cuts=json.loads((HERE.parent/"round1/calibration.json").read_bytes())["protocol"]["gt_size_cutoffs"]
        previous=json.loads((HERE/"soft_nms_dual_summary.json").read_bytes())
        if source!=previous["sources"]:
            raise ValueError("Holdout provenance differs from prior A/B validation")
        a,base_hits=evaluate(rows,[[]]*len(rows),None,arms["A"],cuts,"Holdout A")
        for key in ("ap","ap_by_iou","tp","fp","fn","background_fp","duplicate_fp","by_size"):
            if a[key]!=previous["arms"]["A"][key]:
                raise ValueError(f"Frozen Holdout A parity failed: {key}")
        tick()
        event("Frozen features on Holdout only; reused feature helper displays its historical Calibration label")
        probabilities,shift=features_and_scores(rows,json.loads(model_raw),pilot["train_only"])
        tick()
        transfer,selected=evaluate(rows,probabilities,freeze["weight"],arms["A"],cuts,"Holdout Transfer 0.05")
        tick()
        ci=paired_ci(rows,probabilities,freeze["weight"],arms["A"],20000,42)
        tick()
        prior=json.loads((HERE/"e1-transfer-summary.json").read_bytes())
        calibration=next(r for r in prior["calibration"]["arms"] if r["weight"]==freeze["weight"])
        policy=json.loads((HERE/"e1-transfer-protocol.json").read_bytes())
        gate=judge(transfer,a,policy)
        gain,loss=selected-base_hits,base_hits-selected
        delta={k:transfer[k]-a[k] for k in ("ap","precision","recall","f1","tp","fp","fn",
                                             "background_fp","duplicate_fp","localization_fp","predicted_boxes")}
        verdict=("Go" if gate=="Go" and ci[0]>0 else gate if gate!="Go" else "Research Value")
        d={"run_id":protocol["run_id"],"protocol_sha256":policy_hash,"transfer_freeze_sha256":freeze_hash,
           "sources":source,"weight":freeze["weight"],"images":len(rows),
           "arms":{"A":a,"transfer":transfer},"descriptive_archived":{k:previous["arms"][k] for k in ("B","R1","E1")},
           "delta_vs_a":delta,"relative_ap_pct_vs_a":delta["ap"]/a["ap"]*100,
           "relative_changes_pct_vs_a":{k:100*v/a[k] if a[k] else None for k,v in delta.items()},
           "gt_transitions":{"gain":len(gain),"loss":len(loss),"by_size":{
               name:{"gain":sum(s==i for _,_,s in gain),"loss":sum(s==i for _,_,s in loss),
                     "net_tp":transfer["by_size"][name]["tp"]-a["by_size"][name]["tp"]}
               for i,name in enumerate(SIZES)}},
           "candidate_inventory_per_image":shift["e1_candidates_per_image"],
           "calibration_reference":calibration,"bootstrap":{**protocol["bootstrap"],"delta_ap":delta["ap"],"ci95":ci},
           "numeric_gate":gate,"verdict":verdict,"balanced_research_best":"Soft-NMS A",
           "private_pilot_limitation":"Original proxy per-box candidates and batch files remain unavailable for independent verification",
           "elapsed_seconds":perf_counter()-started}
        args.output.mkdir(parents=True,exist_ok=False)
        write(args.output/"e1-transfer-holdout-summary.json",d)
        tick()
        event(f"Frozen Holdout completed | gate {gate} | verdict {verdict} | CI {ci}")


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("archive","split","e1","e1-receipt","pilot","train-csv","output"):
        parser.add_argument("--"+name,required=True,type=Path)
    run(parser.parse_args())
