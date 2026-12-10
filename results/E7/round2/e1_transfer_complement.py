"""Calibration-only candidate attribution and GT-assisted counterfactuals."""

import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
from time import perf_counter
from zipfile import ZipFile
import csv
import io
import math

import numpy as np
from sklearn.metrics import average_precision_score, roc_auc_score

from src.e5_fusion import verify_freeze
from src.e5_holdout import diagnose
from src.e7_learned_quality import FEATURES, candidate_features, rescore
from src.execution_monitor import resources
from src.progress import event, work_progress
from src.rsna_ap import score
from src.rsna_reference import overlap
from src.s2_scaling import size_index, SIZES

from .e1_transfer import HERE, ROOT, features_and_scores, load_inputs
from .e1_transfer_holdout import pinned_freeze
from .soft_nms_last import linear_trace, sha


def trace(boxes, policy):
    return linear_trace(boxes, policy["candidate_entry_confidence_strict_gt"],
                        policy["final_confidence_strict_gt"], policy["linear_decay_iou_strict_gt"])


def classify(kept, gt):
    hits, fp, dup, _ = diagnose(kept, gt)
    kinds = {i: "TP" for i in hits.values()}
    for i, box in kept:
        if i in fp:
            kinds[i] = ("Background" if not gt else "Duplicate" if i in dup else
                        "Localization" if 0 < max(overlap(box[2:], g) for g in gt) < .50 else "Other")
    return hits, kinds


def difference(old, new):
    return (Counter(kind for i, kind in new.items() if old.get(i) != kind),
            Counter(kind for i, kind in old.items() if new.get(i) != kind))


def oracle_output(current, restored, removed):
    items = {i: box for i, box in current if i not in removed}
    for i, box in restored:
        items.setdefault(i, box)
    return sorted(items.items(), key=lambda item: (-item[1][0], item[0]))


def quantiles(values):
    return dict(zip(("p05", "q1", "median", "q3", "p95"),
                    map(float, np.quantile(values, [.05, .25, .5, .75, .95])))) if values else None


def classifier(path, rows, split):
    base = ROOT / "results/E5"
    verify_freeze(base/"calibration")
    official = json.loads((base/"report-manifest.json").read_bytes())
    protocol = json.loads((base/"calibration/search_protocol.json").read_bytes())["sources"]
    with path.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    if (digest != official["source_zip_sha256"] or digest != protocol["e5b_zip_sha256"]
            or sha(split.read_bytes()) != protocol["e3_split_sha256"]
            or official["audit"]["independent_e1_train_membership"] != "PASS"):
        raise ValueError("Classifier archive provenance differs")
    with ZipFile(path) as archive:
        name, = (name for name in archive.namelist() if Path(name).name == "classification_scores.csv")
        raw = archive.read(name)
    if sha(raw) != protocol["scores_sha256"]:
        raise ValueError("Classifier score member differs")
    result = {}
    allowed = {r["patientId"] for r in rows}
    for item in csv.DictReader(io.StringIO(raw.decode("utf-8"))):
        pid = item["patientId"]
        if pid not in allowed:
            continue  # Do not consume scores or logits from any other split.
        value = float(item["lung_opacity_score"])
        if (pid in result or item["split"] != "calibration"
                or item["checkpoint_sha256"] != protocol["checkpoint_sha256"]
                or item["preprocessing_id"] != protocol["preprocessing"]
                or not math.isfinite(value) or not 0 <= value <= 1):
            raise ValueError("Invalid Calibration classifier record")
        result[pid] = value
    if result.keys() != allowed:
        raise ValueError("Calibration score membership differs")
    return result, {"archive_sha256": digest, "scores_sha256": sha(raw), "checkpoint_sha256": protocol["checkpoint_sha256"]}


def summarize_group(records):
    if not records:
        return {"boxes": 0, "images": 0}
    images = {r["image"]:r for r in records}
    return {"boxes": len(records), "images":len(images),
            "E5_boxes":quantiles([r["e5"] for r in records]),
            "E5_images":quantiles([r["e5"] for r in images.values()]),
            "E5_by_size": subgroup_scores(records, "size"),
            "E5_by_label": subgroup_scores(records, "label"),
            "raw":quantiles([r["raw"] for r in records]), "quality":quantiles([r["quality"] for r in records]),
            "blended_delta":quantiles([r["blend_delta"] for r in records]),
            "blended":quantiles([r["blended"] for r in records]),
            "A_terminal":quantiles([r["A_terminal"] for r in records if r["A_terminal"] is not None]),
            "LQ_terminal":quantiles([r["LQ_terminal"] for r in records if r["LQ_terminal"] is not None]),
            "area":quantiles([r["area"] for r in records]),"aspect":quantiles([r["aspect"] for r in records]),
            "center_x":quantiles([r["x"] for r in records]),"center_y":quantiles([r["y"] for r in records]),
            "flags":dict(Counter(k for r in records for k,v in r["flags"].items() if v)),
            "mechanisms":dict(Counter(r["mechanism"] for r in records))}


def subgroup_scores(records, field):
    groups = defaultdict(list)
    for row in records:
        if row.get(field) is not None:
            groups[row[field]].append(row)
    return {key: {"boxes":len(rows),"images":len({r["image"] for r in rows}),
                  "E5":quantiles([r["e5"] for r in rows])}
            for key,rows in groups.items()}


def separability(positive, negative, unique):
    if unique:
        positive = list({r["image"]:r for r in positive}.values())
        negative = list({r["image"]:r for r in negative}.values())
    p, n = ([r["e5"] for r in group] for group in (positive, negative))
    labels = [1]*len(p)+[0]*len(n)
    if not p or not n:
        return None
    curve = [[sum(v>=t for v in p)/len(p),sum(v<t for v in n)/len(n)] for t in sorted(set(p+n))]
    return {"positive":len(p),"negative":len(n),"roc_auc":roc_auc_score(labels,p+n),
            "average_precision":average_precision_score(labels,p+n),
            "max_background_removed_at_tp_retention":{str(f):max(y for x,y in curve if x>=f) for f in (.8,.9,1.)},
            "curve":sorted({tuple(point) for point in curve})}


def metrics(rows, outputs, policy, cuts, label):
    counts = Counter()
    strata = {s:Counter() for s in SIZES}
    def feed(tick):
        for row, kept in zip(rows, outputs, strict=True):
            gt = row["gt"]
            hits, kinds = classify(kept,gt)
            counts.update(kinds.values())
            for i,g in enumerate(gt):
                counter = strata[SIZES[size_index(g,cuts)]]
                counter["gt"] += 1
                counter["tp"] += i in hits
            tick()
            yield {**row, "predictions":[box for _,box in kept]}
    with work_progress(label,len(rows),unit="image") as tick:
        report = score(feed(tick),policy["final_confidence_strict_gt"])
    tp=counts["TP"]
    total=sum(v["gt"] for v in strata.values())
    submitted=sum(counts.values())
    return {"ap":report["mean_image_ap"],"iou_ap":report["mean_image_precision_by_iou"],
            "tp":tp,"fp":submitted-tp,"fn":total-tp,"recall":tp/total,
            "precision":tp/submitted if submitted else 0.,"f1":2*tp/(total+submitted),
            "fp_types":{k:counts[k] for k in ("Background","Duplicate","Localization","Other")},
            "size":{s:dict(v,recall=v["tp"]/v["gt"]) for s,v in strata.items()}}


def diagnose_weight(rows, probs, e5, weight, policy, cuts, model, baseline):
    groups=defaultdict(list)
    totals=Counter()
    small=Counter()
    size_changes={name:Counter() for name in SIZES}
    outputs=defaultdict(list)
    entry, floor = (policy[k] for k in ("candidate_entry_confidence_strict_gt","final_confidence_strict_gt"))
    progress=0
    total=sum(len(row["predictions"]) for row in rows)
    with work_progress(f"Attribution {weight:.2f}",len(rows),unit="image") as tick:
        for index,(row,q,(a, a_end)) in enumerate(zip(rows,probs,baseline,strict=True)):
            raw, gt = row["predictions"], row["gt"]
            blend = [[s,0,*geom] for s,*geom in rescore([[b[0],*b[2:]] for b in raw],q,weight)]
            lq, lq_end = trace(blend,policy)
            am, ak = classify(a,gt)
            lm, lk = classify(lq,gt)
            additions, removals = difference(ak,lk)
            totals.update({f"gain_{k}":v for k,v in additions.items()})
            totals.update({f"loss_{k}":v for k,v in removals.items()})
            totals["added_box"] += len(lk.keys()-ak.keys())
            totals["removed_box"] += len(ak.keys()-lk.keys())
            common = ak.keys() & lk.keys()
            ao,lo = ([i for i,_ in arm if i in common] for arm in (a,lq))
            totals["changed_retained_rank"] += sum(i!=j for i,j in zip(ao,lo,strict=True))
            ai,li = ({i:g for g,i in hits.items()} for hits in (am,lm))
            totals["changed_retained_gt"] += sum(ai[i]!=li[i] for i in ai.keys() & li.keys())
            totals["retained_entered_TP"] += len((li.keys()-ai.keys()) & common)
            totals["retained_left_TP"] += len((ai.keys()-li.keys()) & common)
            totals["was_empty"] += not a and bool(lq)
            totals["became_empty"] += not lq and bool(a)
            prior=np.asarray(candidate_features([[b[0],*b[2:]] for b in raw],1024,1024))
            for g in lm.keys()-am.keys():
                size_changes[SIZES[size_index(gt[g],cuts)]]["gain"]+=1
            for g in am.keys()-lm.keys():
                size_changes[SIZES[size_index(gt[g],cuts)]]["loss"]+=1
            def record(group,i,g=None):
                f=dict(zip(FEATURES,prior[i],strict=True))
                flags={"raw_le_010":raw[i][0]<=.10,"isolated":f["neighbors_iou_ge_010"]==0,
                       "overlap_competition":f["max_neighbor_iou"]>.50,
                       "extreme_z":bool((abs((prior[i]-model["mean"])/model["scale"])>8).any()),
                       "saturated":q[i] <= 1e-6 or q[i] >= 1-1e-6, "previously_empty":not a,
                       "reordered":ao!=lo, "new_box":i not in ak,
                       "less_decay":i in a_end and i in lq_end and blend[i][0]-lq_end[i] < raw[i][0]-a_end[i],
                       "model_uplift":blend[i][0]>raw[i][0]}
                reason=("new entry" if i in lk and i not in a_end else
                        "lost entry" if i in ak and i not in lq_end else
                        "post-decay threshold" if (i in ak)!=(i in lk) else
                        "retained / assignment" )
                groups[group].append(dict(image=index,e5=e5[row["patientId"]],raw=raw[i][0],quality=q[i],
                    blend_delta=blend[i][0]-raw[i][0],blended=blend[i][0],
                    A_terminal=a_end.get(i),LQ_terminal=lq_end.get(i),area=f["area_fraction"],aspect=math.exp(f["log_aspect"]),
                    x=f["center_x"],y=f["center_y"],flags=flags,mechanism=reason,
                    label=row["group"],
                    size=SIZES[size_index(gt[g],cuts)] if g is not None else None))
            for g,i in am.items():
                record("A_TP",i,g)
                if g not in lm:
                    record("lost_GT",i,g)
            for g,i in lm.items():
                if g not in am:
                    record("gained_GT",i,g)
            for i,kind in ak.items():
                if kind=="Background":
                    record("A_Background",i)
                if kind != "TP" and lk.get(i)!=kind:
                    record("removed_"+kind,i)
            for i,kind in lk.items():
                if kind != "TP" and ak.get(i)!=kind:
                    record("added_"+kind,i)
                if not a:
                    record("new_image_boxes",i)
            # Report missing Small GT by first detectable barrier independently in each arm.
            rescue={}
            for g,target in enumerate(gt):
                if size_index(target,cuts)!=0:
                    continue
                eligible=[i for i,b in enumerate(raw) if overlap(b[2:],target)>=.50]
                if g not in lm and eligible:
                    i = min(eligible,key=lambda i:(-overlap(raw[i][2:],target),-blend[i][0],i))
                    rescue[i]=[max(blend[i][0], float(np.nextafter(floor,1.))),*blend[i][1:]]
                for label,hit,kept,source in (("A",am,ak,raw),("LQ",lm,lk,blend)):
                    state=("matched" if g in hit else "no_candidate" if not raw else
                           "localization" if not eligible else
                           "entry" if all(source[i][0]<=entry for i in eligible) else
                           "pairing" if any(i in kept for i in eligible) else "decay")
                    small[f"{label}_{state}"]+=1
            if weight==.05:
                banned={i for i,k in lk.items() if k=="Background" and i not in ak}
                restoration=[(i,b) for i,b in a if i in {am[g] for g in am.keys()-lm.keys()}]
                outputs["Oracle A"].append(oracle_output(lq,[],banned))
                outputs["Oracle B"].append(oracle_output(lq,restoration,set()))
                outputs["Oracle C"].append(oracle_output(lq,restoration,banned))
                outputs["Oracle D"].append(oracle_output(lq,list(rescue.items()),set()))
                outputs["Oracle D + A"].append(oracle_output(lq,list(rescue.items()),banned))
                small_hits = {i for g,i in lm.items() if size_index(gt[g],cuts)==0}
                ordered = sorted(lq,key=lambda item:item[0] not in small_hits)
                ranked = [(i,[original[0],*b[1:]]) for (i,b),(_,original) in zip(ordered,lq,strict=True)]
                outputs["Oracle D rank only"].append(oracle_output(ranked,[],set()))
            progress += len(raw)
            tick(boxes=f"{progress}/{total}")
    for name in ("TP","Background","Duplicate","Localization","Other"):
        for direction in ("gain","loss"):
            totals.setdefault(f"{direction}_{name}",0)
    return {"totals":dict(totals),"small":dict(small),"size_transitions":size_changes,
            "groups":{k:summarize_group(v) for k,v in groups.items()},
            "separation":{label:separability(groups["gained_GT"],groups["added_Background"],unique)
                          for label,unique in (("box",False),("image",True))}}, outputs


def run(args):
    start=perf_counter()
    event(resources(args.archive.parent))
    _,freeze,_,freeze_hash=pinned_freeze()
    with work_progress("Calibration diagnosis",6,unit="stage") as tick:
        rows,model,arms,pilot,source=load_inputs(args)
        if source != freeze["sources"]:
            raise ValueError("Transfer sources differ from Freeze")
        split=json.loads(args.split.read_bytes())
        allowed=set(split["calibration"])
        held_out=set(split["held_out"])
        if len(allowed)!=2668 or len(held_out)!=2669 or allowed & held_out:
            raise ValueError("Fixed E3 split is incomplete or overlapping")
        e5,e5_source=classifier(args.classifier,rows,args.split)
        tick()
        quality,shift=features_and_scores(rows,model,pilot)
        cuts=json.loads((HERE.parent/"round1/calibration.json").read_bytes())["protocol"]["gt_size_cutoffs"]
        with work_progress("Trace A and B",len(rows),unit="image") as advance:
            baseline=[]
            b=[]
            for row in rows:
                baseline.append(trace(row["predictions"],arms["A"]))
                b.append(trace(row["predictions"],arms["B"])[0])
                advance()
        tick()
        historical=json.loads((HERE/"e1-transfer-summary.json").read_bytes())["calibration"]
        comparisons={}
        oracles={}
        for record in historical["arms"]:
            w=record["weight"]
            data,outputs=diagnose_weight(rows,quality,e5,w,arms["A"],cuts,model,baseline)
            for group, key in (("Background","background_fp"),("Duplicate","duplicate_fp"),
                               ("Localization","localization_fp")):
                if data["totals"][f"gain_{group}"]-data["totals"][f"loss_{group}"] != record["delta_vs_a"][key]:
                    raise ValueError(f"Attribution failed reconciliation: {w}, {group}")
            if sum(v.get("gain",0) for v in data["size_transitions"].values())!=record["gain"] or (
                    sum(v.get("loss",0) for v in data["size_transitions"].values())!=record["loss"]):
                raise ValueError("GT transitions do not reconcile")
            comparisons[str(w)] = data
            if outputs:
                oracles = outputs
            tick()
        reference_b=metrics(rows,b,arms["B"],cuts,"B descriptive frozen scoring")
        oracle_results={k:metrics(rows,v,arms["A"],cuts,k) for k,v in oracles.items()}
        data={"run_id":"e7-lq-e5-calibration-diagnostics-v1","partition":"calibration","images":len(rows),
              "freeze_sha256":freeze_hash,"transfer_sources":source,"classifier":e5_source,
              "association":comparisons,"distribution":shift,"oracle":oracle_results,"B":reference_b,
              "wall_seconds":perf_counter()-start}
        with args.output.open("x",encoding="utf-8") as stream:
            json.dump(data,stream,indent=2,allow_nan=False)
        tick()


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("archive","split","pilot","train-csv","classifier","output"):
        parser.add_argument("--"+name,type=Path,required=True)
    run(parser.parse_args())
