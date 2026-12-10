"""E6 Phase 1, one fixed B transfer and Calibration-only counterfactual diagnostics."""

import argparse
from collections import Counter, defaultdict
import csv
import io
import json
import math
from pathlib import Path
from time import perf_counter
from zipfile import ZipFile

from sklearn.metrics import average_precision_score, roc_auc_score

from results.E7.round2.e1_transfer import HERE as R2, ROOT, features_and_scores, judge, load_inputs
from results.E7.round2.e1_transfer_complement import classifier, classify, metrics, oracle_output, trace
from results.E7.round2.e1_transfer_holdout import pinned_freeze
from results.E7.round2.soft_nms_last import sha
from src.e7_learned_quality import rescore
from src.execution_monitor import resources
from src.progress import event, work_progress
from src.rsna_reference import overlap
from src.s2_scaling import SIZES, size_index


def read(path):
    return json.loads(path.read_bytes())


def load_e2(path, e1_rows):
    manifest_path = ROOT / "results/E3/phase2/manifest.json"
    manifest = read(manifest_path)
    run = manifest["settings"]
    published = (manifest_path.parent / "calibration_nms.csv").read_bytes()
    if sha(published) != manifest["files"]["calibration_nms.csv"]["sha256"]:
        raise ValueError("Published E3 Calibration metrics are unverified")
    expected = next(r for r in csv.DictReader(io.StringIO(published.decode())) if
                    r["model"] == "E2" and float(r["nms_iou"]) == .70)
    prefix = "runs/e3_nms_phase2_v1/calibration/E2/nms_0.70/"
    names = ["config.json","predictions_manifest.json","predictions.jsonl","timing.json"]
    with ZipFile(path) as archive:
        if any(archive.namelist().count(prefix + n) != 1 for n in names):
            raise ValueError("Missing or duplicate E2 Calibration archive member")
        config, receipt, payload, timing = (archive.read(prefix+n) for n in names)
    settings = {"run":run,"model":"E2","phase":"calibration","nms_iou":.70,
                "ordered_ids_sha256":sha("\n".join(r["patientId"] for r in e1_rows).encode())}
    receipt = json.loads(receipt)
    entry = receipt["files"]["predictions.jsonl"]
    model = read(ROOT/"results/E2/report-manifest.json")["checkpoint_sha256"]["weights/best.pt"]
    if (json.loads(config)!=settings or receipt["settings"]!=settings or
            (sha(payload),len(payload))!=(entry["sha256"],entry["bytes"]) or
            model!=run["models"]["E2"]["best_sha256"] or
            (run["floor"],run["max_det"],run["image_size"]) != (.001,300,512)):
        raise ValueError("E2 source or checkpoint mismatch")
    rows=[json.loads(line) for line in payload.splitlines()]
    for a,b in zip(e1_rows,rows,strict=True):
        if any(a[k]!=b[k] for k in ("patientId","gt","group")):
            raise ValueError("Calibration order, groups or GT differ")
        boxes=b["predictions"]
        if len(boxes)>300 or any(len(box)!=6 or not all(map(math.isfinite, box)) or
                not (.001 <= box[0] <= 1 and box[1]==0 and 0 <= box[2] < box[2]+box[4] <=1024 and
                     0 <= box[3] < box[3]+box[5] <=1024) for box in boxes):
            raise ValueError("Invalid archived E2 candidate")
    return rows,expected,{"predictions_sha256":sha(payload),"manifest_sha256":sha(manifest_path.read_bytes()),
                          "checkpoint_sha256":model,"candidate_boxes":sum(len(r["predictions"]) for r in rows),
                          "calibration_archive_bytes":len(payload),"historical_timing":json.loads(timing)}


def max_iou(box, items):
    return max((overlap(box[2:],b[2:]) for b in items),default=0.)


def signals(records):
    """Raw-direction descriptive metrics; no thresholds selected and no model fit."""
    if not records:
        return None
    positive=[label for label, _ in records]
    if not any(positive) or all(positive):
        return {"positive":sum(positive),"negative":len(positive)-sum(positive),"scores":{}}
    return {"positive":sum(positive),"negative":len(positive)-sum(positive),
            "scores":{key:{"auc":roc_auc_score(positive,v),"ap":average_precision_score(positive,v)}
                      for key in records[0][1]
                      for v in [[f[key] for _,f in records]]}}


def transitions(reference,candidate,gt,cuts,counter):
    for key,ids in (("gain",candidate.keys()-reference.keys()),("loss",reference.keys()-candidate.keys())):
        counter[key]+=len(ids)
        for i in ids:
            counter[f"{SIZES[size_index(gt[i],cuts)]}_{key}"]+=1


def oracular_add(base, restorations):
    """Keep all base boxes; namespace second-detector local IDs before stable sorting."""
    return oracle_output(base, [(i+300,b) for i,b in restorations],set())


def run(args):
    started=perf_counter()
    if args.output.exists():
        raise FileExistsError("Use a new diagnostic receipt")
    event(resources(args.archive.parent))
    with work_progress("E6 Phase 1",5,unit="stage") as step:
        _,freeze,_,freeze_hash=pinned_freeze()
        rows,model,policy,pilot,source=load_inputs(args)
        if source!=freeze["sources"] or policy["A"]!=freeze["inference"] or freeze["weight"]!=.05:
            raise ValueError("Transfer contract differs")
        split=read(args.split)
        allowed=set(split["calibration"])
        held_out=set(split["held_out"])
        if len(held_out)!=2669 or len(allowed)!=2668 or allowed & held_out:
            raise ValueError("Calibration isolation failed")
        second,expected,e2_source=load_e2(args.e2_archive,rows)
        e5,e5_source=classifier(args.classifier,rows,args.split)
        cuts=read(R2.parent/"round1/calibration.json")["protocol"]["gt_size_cutoffs"]
        step()

        probs,shift=features_and_scores(rows,model,pilot)
        step()
        ordered=defaultdict(list)
        groups=defaultdict(list)
        differences=Counter()
        changes=defaultdict(Counter)
        counts=Counter()
        all_boxes=shift["e1_candidates"]+e2_source["candidate_boxes"]
        with work_progress("Trace A-only, fixed B transfer and E2 cross-support",len(rows),unit="image") as tick:
            completed=0
            for row,e2,q in zip(rows,second,probs,strict=True):
                raw,gt=row["predictions"],row["gt"]
                a,a_end=trace(raw,policy["A"])
                b,b_end=trace(raw,policy["B"])
                b_ids={i for i,_ in b}
                if b!=[(i,p) for i,p in a if p[0]>.10]:
                    raise ValueError("B is not the expected A subset")
                blend=[[s,0,*box] for s,*box in rescore([[v[0],*v[2:]] for v in raw],q,freeze["weight"])]
                bq,bq_end=trace(blend,policy["B"])
                e1=[(i,p) for i,p in enumerate(raw) if p[0]>.10]
                e2_kept=[(i,p) for i,p in enumerate(e2["predictions"]) if p[0]>.10]
                am,ak=classify(a,gt)
                bm,_=classify(b,gt)
                qm,qk=classify(bq,gt)
                e1m,_=classify(e1,gt)
                em,ek=classify(e2_kept,gt)
                for n, kept in (("E1",e1),("A",a),("B",b),("B_plus_quality",bq),("E2",e2_kept)):
                    ordered[n].append(kept)
                transitions(bm,qm,gt,cuts,changes["B_plus_quality_vs_B"])
                transitions(am,qm,gt,cuts,changes["B_plus_quality_vs_A"])
                counts["B_quality_added_boxes"]+=len(qk.keys()-b_ids)
                counts["B_quality_removed_boxes"]+=len(b_ids-qk.keys())
                counts["B_quality_added_from_A_only"]+=sum(i not in b_ids and i in qk for i,k in a)
                counts["B_gained_GT_already_A"]+=sum(g in am for g in qm.keys()-bm.keys())
                counts["B_gained_GT_new_entry"]+=sum(qm[g] not in b_end for g in qm.keys()-bm.keys())
                counts["B_lost_GT_post_decay"]+=sum(bm[g] in bq_end and bq_end[bm[g]]<=.10 for g in bm.keys()-qm.keys())

                useful={am[g] for g in am.keys()-bm.keys()}
                ordered["B_oracle_A_only"].append(oracle_output(b,[(i,p) for i,p in a if i in useful and i not in b_ids],set()))
                for i,p in a:
                    if i in b_ids:
                        continue
                    differences[ak[i]]+=1
                    extra=max_iou(p,(z for j,z in a if j in b_ids))
                    support=max_iou(p,(z for _,z in e2_kept))
                    binary=i in useful
                    groups["A_only"].append((binary,{"raw_confidence":raw[i][0],"final_confidence":p[0],"learned_quality":q[i],
                        "e5":e5[row["patientId"]],"B_overlap":extra, "E2_overlap":support,
                        "area":p[4]*p[5]/1024**2,"aspect":p[4]/p[5],
                        "neighbors":sum(i!=j and overlap(p[2:],z[2:])>=.10 for j,z in enumerate(raw))}))
                    if support>=.50:
                        differences["E2_supported_rescue" if binary else "E2_supported_other"]+=1
                differences["images"]+=len(a)>len(b)
                for name,kept,hits in (("E1",e1,e1m),("A",a,am),("B",b,bm)):
                    transitions(hits,em,gt,cuts,changes[f"E2_vs_{name}"])
                    independently_hit={em[g] for g in em.keys()-hits.keys()}
                    ordered[f"{name}_oracle_E2"].append(
                        oracular_add(kept,[(i,p) for i,p in e2_kept if i in independently_hit]))
                    candidates=[p for _,p in kept]
                    for i,p in e2_kept:
                        support=max_iou(p,candidates)
                        if support>=.50:
                            counts[f"E2_supported_{name}_{ek[i]}"]+=1
                            counts[f"E2_supported_{name}_rescue"]+= i in independently_hit
                        else:
                            groups[f"E2_unsupported_by_{name}"].append((i in independently_hit,
                                {"confidence":p[0],"max_base_iou":support,"all_E1_overlap":max_iou(p,raw),
                                 "area":p[4]*p[5]/1024**2,"aspect":p[4]/p[5]}))
                completed+=len(raw)+len(e2["predictions"])
                tick(boxes=f"{completed}/{all_boxes}")
        step()

        reports={}
        for name,kept in ordered.items():
            # All scored output boxes already passed their own policy. A-only oracle
            # retains the original A tail scores, so use the lower bound for that arm.
            reports[name]=metrics(rows,kept,{"final_confidence_strict_gt":.05},cuts,name)
        historical=read(R2/"e1-transfer-summary.json")["calibration"]
        for name,key in (("A","A"),("B","B_descriptive")):
            if abs(reports[name]["ap"]-historical[key]["ap"])>1e-12:
                raise ValueError(f"Archived Calibration baseline {name} differs")
        if sum(differences[k] for k in ("TP","Background","Duplicate","Localization","Other"))!=208:
            raise ValueError("Expected exactly 208 A-only boxes")
        e2=reports["E2"]
        if any(e2[k]!=int(expected[k]) for k in ("tp","fp","fn")) or abs(
                e2["fp_types"]["Background"]/int(expected["background_images"])-float(expected["background_fp_per_image"]))>1e-12:
            raise ValueError("E2 does not match the published Calibration operating point")
        step()
        a,bq=(reports[k] for k in ("A","B_plus_quality"))
        def gate_record(report):
            return {**report,"by_size":report["size"],"background_fp":report["fp_types"]["Background"],
                    "duplicate_fp":report["fp_types"]["Duplicate"]}
        authorized_policy=read(R2/"e1-transfer-protocol.json")
        report={"run_id":"e6-phase1-calibration-v1","partition":"calibration","images":len(rows),
                "E1_candidates":shift["e1_candidates"],"source":source,"e2_source":e2_source,"e5_source":e5_source,
                "quality_freeze_sha256":freeze_hash,"fixed_test":{"weight":freeze["weight"],"policy":policy["B"]},
                "reports":reports,"A_only":dict(differences),"transitions":changes,"support_counts":counts,
                "signals":{k:signals(v) for k,v in groups.items()},
                "B_quality_screen":{"vs_A":judge(gate_record(bq),gate_record(a),authorized_policy),
                                    "vs_B":judge(gate_record(bq),gate_record(reports["B"]),authorized_policy)},
                "wall_seconds":perf_counter()-started}
        with args.output.open("x",encoding="utf-8") as output:
            json.dump(report,output,indent=2,allow_nan=False)
        step()


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("archive","split","pilot","train-csv","classifier","e2-archive","output"):
        parser.add_argument("--"+name,type=Path,required=True)
    run(parser.parse_args())
