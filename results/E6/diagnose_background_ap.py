"""CPU attribution on frozen A/B/P1/TTA, with GT-only counterfactuals."""
import argparse
from collections import Counter, defaultdict
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter
from zipfile import ZipFile
import json

from results.E6.run_p1 import HERE, RESULTS, classify, frozen, load_e1, load_e2, oracle_output, read, select, sha, trace, transitions, write
from results.E6.run_tta_external_cpu import load_flip, outputs
from results.E7.round2.soft_nms_dual import load_holdout
from src.progress import work_progress
from src.rsna_ap import IOU_THRESHOLDS, image_precision
from src.rsna_reference import overlap


def image_ap(kept, gt):
    values = [image_precision([(b[0],b[2:]) for _,b in kept],gt,t) for t in IOU_THRESHOLDS]
    return None if values[0] is None else sum(values)/len(values)


def added_ids(old,new):
    a=Counter(tuple(b[2:]) for _,b in old)
    ids=set()
    for i,b in new:
        key=tuple(b[2:])
        if a[key]:
            a[key]-=1
        else:
            ids.add(i)
    return ids


def lift(numerator,denominator,removed):
    return numerator/(denominator-removed)-numerator/denominator if removed else 0.


def diagnose_split(rows,donors,flips,policies,cuts):
    totals=defaultdict(Counter)
    changes=defaultdict(Counter)
    distribution=defaultdict(lambda:defaultdict(Counter))
    hits_oracle=Counter()
    image_choice=Counter()
    with work_progress("Per-image AP and Oracle attribution",len(rows),unit="image") as tick:
        for row, donor, fl in zip(rows,donors,flips,strict=True):
            raw,gt,group=row["predictions"],row["gt"],row["group"]
            a,_=trace(raw,policies["A"])
            b,_=trace(raw,policies["B"])
            add,_=select(raw,donor["predictions"],b)
            p1=oracle_output(b,[(add[0]+300,add[1])] if add else [],set())
            t=outputs(raw,fl,policies["A"],"T2")
            arms=dict(A=a,B=b,P1=p1,TTA=t)
            matches={}
            errors={}
            high={}
            for name,kept in arms.items():
                match,kinds=classify(kept,gt)
                matches[name]=match
                errors[name]=kinds
                high[name]={g for g,i in match.items() if overlap(dict(kept)[i][2:],gt[g])>.65}
                total=totals[name]
                ap=image_ap(kept,gt)
                total["sum_ap"]+=ap or 0.
                total["denominator"]+=ap is not None
                total["gt"]+=len(gt)
                total["tp"]+=len(match)
                total["positive_images"]+=bool(gt)
                total["high_iou_tp"]+=len(high[name])
                if not gt and kept:
                    total["background_images"]+=1
                if gt:
                    corrected=[(i,[box[0],box[1],*gt[g]]) if i in match.values() else (i,box)
                               for i,box in kept for g in [next((g for g,j in match.items() if j==i),None)]]
                    total["localization_sum_delta"]+=image_ap(corrected,gt)-ap
            if gt:
                union=set().union(*(set(v) for v in matches.values()))
                transitions({},dict.fromkeys(union),gt,cuts,hits_oracle)
                for name in arms:
                    others=set().union(*(set(m) for k,m in matches.items() if k!=name))
                    transitions({},dict.fromkeys(matches[name].keys()-others),gt,cuts,changes[name+"_only"])
                image_choice["sum_ap"]+=max(image_ap(kept,gt) for kept in arms.values())
            for ref,name in (("B","P1"),("A","TTA"),("P1","TTA"),("A","B")):
                transitions(matches[ref],matches[name],gt,cuts,changes[f"{name}_vs_{ref}"])
                high_change=changes[f"{name}_vs_{ref}"]
                high_change["high_iou_gain"]+=len(high[name]-high[ref])
                high_change["high_iou_loss"]+=len(high[ref]-high[name])
                old,new=arms[ref],arms[name]
                added=added_ids(old,new)
                if not added:
                    continue
                _, kinds=classify(new,gt)
                bucket=distribution[f"{name}_vs_{ref}"][f"{group}|{'already_boxed' if old else 'previously_empty'}"]
                bucket["images_with_added_boxes"]+=1
                bucket["added_boxes"]+=len(added)
                if not gt:
                    bucket["added_background_fp"]+=len(added)
                    bucket["new_zero_ap_images"]+=not old
                else:
                    fp={i for i in added if kinds[i]!="TP"}
                    bucket["added_positive_fp"]+=len(fp)
                    prior_fp=any(kind!="TP" for kind in errors[ref].values())
                    bucket["images_with_added_fp_and_prior_fp" if prior_fp else
                           "images_with_added_fp_and_no_prior_fp"]+=bool(fp)
                    bucket["added_positive_tp"]+=len(added)-len(fp)
                    clean=[(i,p) for i,p in new if i not in fp]
                    bucket["positive_fp_oracle_sum_delta"]+=image_ap(clean,gt)-image_ap(new,gt)
            tick()
    for name,t in totals.items():
        t["ap"]=t["sum_ap"]/t["denominator"]
        t["all_background_oracle_delta"]=lift(t["sum_ap"],t["denominator"],t["background_images"])
        t["localization_oracle_delta"]=t["localization_sum_delta"]/t["denominator"]
        t["positive_image_policy_choice_delta"]=(image_choice["sum_ap"]-t["sum_ap"])/t["denominator"]
    for contrast,groups in distribution.items():
        t=totals[contrast.split("_vs_")[0]]
        for bucket in groups.values():
            bucket["new_background_oracle_delta"]=lift(t["sum_ap"],t["denominator"],bucket["new_zero_ap_images"])
            bucket["positive_fp_oracle_delta"]=bucket["positive_fp_oracle_sum_delta"]/t["denominator"]
        totals[contrast]["new_background_oracle_delta"]=lift(t["sum_ap"],t["denominator"],
                                                               sum(c["new_zero_ap_images"] for c in groups.values()))
    return {"methods":totals,"transitions":changes,"added_box_distribution":distribution,
            "union_gt_hits":hits_oracle}


def held_donors(archive,rows,expected_digest):
    name="runs/e3_nms_phase2_v1/held_out/E2/nms_0.70/predictions.jsonl"
    with ZipFile(archive) as bundle:
        raw=bundle.read(name)
    if sha(raw)!=expected_digest:
        raise ValueError("E2 Holdout differs from already accepted P1 receipt")
    donors=[json.loads(line) for line in raw.splitlines()]
    for a,b in zip(rows,donors,strict=True):
        if any(a[k]!=b[k] for k in ("patientId","group","gt")):
            raise ValueError("Donor split differs")
    return donors


def run(args):
    start=perf_counter()
    if args.output.exists():
        raise FileExistsError(args.output)
    _,policies=frozen()
    path=RESULTS/"E6"
    tta=read(path/"tta-external-results.json")
    p1=read(path/"p1-external-holdout.json")
    cal_p1=read(path/"p1-calibration.json")
    acceptance=read(path/"tta-external-source-receipt.json")
    cuts=read(HERE.parent/"round1/calibration.json")["protocol"]["gt_size_cutoffs"]
    results={}
    with ZipFile(args.intake) as bundle, TemporaryDirectory(dir=args.output.parent) as tmp:
        for partition in ("calibration","held_out"):
            if partition=="calibration":
                rows,_=load_e1(args.archive,args.split)
                donors,_,_=load_e2(args.archive,rows)
            else:
                rows,_=load_holdout(args)
                donors=held_donors(args.archive,rows,p1["E2_predictions_sha256"])
            flips=load_flip(bundle,Path(tmp)/partition,partition,[r["patientId"] for r in rows],acceptance)
            data=diagnose_split(rows,donors,flips,policies,cuts)
            baseline=cal_p1["reports"] if partition=="calibration" else p1["metrics"]
            expected={k:baseline[k]["ap"] for k in ("B","P1")}
            expected.update(A=tta["validation"][partition]["metrics"]["A"]["ap"],
                            TTA=tta["validation"][partition]["metrics"]["T2"]["ap"])
            if any(abs(data["methods"][k]["ap"]-v)>1e-12 for k,v in expected.items()):
                raise ValueError("Formal AP parity failed")
            results[partition]=data
    write(args.output,{"run_id":"e6-background-ap-diagnostic-v1","partitions":results,
                       "sources":{"tta":sha((path/"tta-external-results.json").read_bytes()),
                                  "p1":sha((path/"p1-external-holdout.json").read_bytes()),
                                  "intake":tta["freeze"]["intake_sha256"]},
                       "elapsed_seconds":perf_counter()-start})


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("archive","split","intake","e1","e1-receipt","output"):
        p.add_argument("--"+k,type=Path,required=True)
    run(p.parse_args())
