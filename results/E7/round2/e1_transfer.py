"""CPU-only application of frozen Train-only learned quality to E1 Calibration."""

import argparse
from collections import Counter
import json
import math
from pathlib import Path
from time import perf_counter
from zipfile import ZipFile

import numpy as np

from src.e5_holdout import diagnose
from src.e7_learned_quality import FEATURES, candidate_features, rescore
from src.e7_round1 import go
from src.execution_monitor import ProgressState
from src.progress import event, work_progress
from src.rsna_ap import score
from src.rsna_reference import overlap
from src.s1_localization import describe
from src.s2_scaling import SIZES, size_index

from .soft_nms_dual import frozen
from .soft_nms_last import linear_trace, sha
from .verify_quality_pilot import verify

HERE = Path(__file__).parent
ROOT = HERE.parents[2]


def load_inputs(args):
    acceptance = verify(args.pilot, args.train_csv)
    if acceptance["verdict"] != "GO_TRAIN_ONLY_TRANSFER_PROPOSAL":
        raise ValueError("Train-only pilot gate did not pass")
    with ZipFile(args.pilot) as z:
        model_raw = z.read("quality/full.json")
    model = json.loads(model_raw)
    refs, arms = frozen()
    a = json.loads((HERE/"soft_nms_last_freeze.json").read_bytes())
    original = json.loads((HERE/"soft_nms_score_freeze.json").read_bytes())
    e3 = (ROOT/"results/E3/phase2/manifest.json").read_bytes()
    split = args.split.read_bytes()
    if (sha(e3) != original["source"]["e3_manifest_sha256"]
            or sha(split) != a["phase1_split_sha256"]):
        raise ValueError("E3 source receipt or calibration split differs")
    settings = json.loads(e3)["settings"]
    ids = json.loads(split)["calibration"]
    if len(ids) != 2668 or len(set(ids)) != 2668:
        raise ValueError("Calibration inventory differs")
    with ZipFile(args.archive) as z:
        prefix = "E3/runs/e3_nms_phase2_v1/calibration/E1/nms_0.70/"
        names = ["config.json","predictions_manifest.json","predictions.jsonl"]
        if any(z.namelist().count(prefix+n) != 1 for n in names):
            raise ValueError("Calibration archive member is missing or duplicated")
        config,receipt = (json.loads(z.read(prefix+n)) for n in names[:2])
        payload = z.read(prefix+names[2])
    expected = {"run":settings,"model":"E1","phase":"calibration","nms_iou":.70,
                "ordered_ids_sha256":sha("\n".join(ids).encode())}
    entry = receipt["files"]["predictions.jsonl"]
    if (config!=expected or receipt["settings"]!=expected or sha(payload)!=a["calibration_input_sha256"]
            or sha(payload)!=entry["sha256"] or len(payload)!=entry["bytes"]
            or (settings["floor"],settings["max_det"],settings["image_size"]) != (.001,300,512)):
        raise ValueError("Calibration prediction contract differs")
    rows = [json.loads(line) for line in payload.splitlines()]
    if [r["patientId"] for r in rows] != ids:
        raise ValueError("Calibration ID order differs")
    pilot = acceptance["train_only"]
    predictor_contract = json.loads((ROOT/"configs/E7-pilot.json").read_bytes())["prediction"]
    if (predictor_contract["floor"],predictor_contract["nms_iou"],predictor_contract["max_det"]) != (.001,.70,300):
        raise ValueError("Pilot and E1 inference archive contract differs")
    return rows,model,arms,pilot,{"calibration_predictions_sha256":sha(payload),"phase1_split_sha256":sha(split),
        "checkpoint_sha256":settings["models"]["E1"]["best_sha256"],"pilot_zip_sha256":acceptance["zip_sha256"],
        "model_sha256":sha(model_raw),"baseline_freeze_sha256":refs["freeze_sha256"]}


def features_and_scores(rows,model,pilot):
    if model["features"]!=list(FEATURES) or model["classes"]!=[0,1]:
        raise ValueError("Model feature order or classes differ")
    vectors = [np.asarray(model[k],dtype=float) for k in ("mean","scale","coefficients")]
    mean,scale,coef = vectors
    intercept = float(model["intercept"])
    if (any(x.shape!=(len(FEATURES),) or not np.isfinite(x).all() for x in vectors)
            or (scale<=0).any() or not math.isfinite(intercept)):
        raise ValueError("Invalid frozen scaler or coefficients")
    features,counts,probs = [],[],[]
    total = sum(len(r["predictions"]) for r in rows)
    completed = 0
    with work_progress("Calibration feature generation",len(rows),unit="image") as tick:
        for row in rows:
            if any(len(b)!=6 or b[1]!=0 for b in row["predictions"]):
                raise ValueError("Invalid archived candidate class/shape")
            boxes = [[b[0],*b[2:]] for b in row["predictions"]]
            f = candidate_features(boxes,1024,1024)
            counts.append(len(f))
            features.extend(f)
            completed += len(f)
            tick(boxes=f"{completed}/{total}")
    x = np.asarray(features,dtype=float)
    z = (x-mean)/scale
    logits = z @ coef + intercept
    if not np.isfinite(x).all() or not np.isfinite(z).all() or not np.isfinite(logits).all():
        raise ValueError("Nonfinite E1 features, standardized values or logits")
    p = 1/(1+np.exp(-np.clip(logits,-700,700)))
    offset = 0
    for count in counts:
        probs.append(p[offset:offset+count].tolist())
        offset += count
    stats = {name:{"raw":describe(x[:,i]),"z":describe(z[:,i]),"z_min":float(z[:,i].min()),
                   "z_max":float(z[:,i].max()),"abs_z_gt_8":int((abs(z[:,i])>8).sum()),
                   "pilot_fit_mean":float(mean[i]),"pilot_fit_scale":float(scale[i])}
             for i,name in enumerate(FEATURES)}
    return probs,{"e1_candidates_per_image":describe(counts),"e1_candidates":total,
        "pilot_candidates_per_image_mean":{k:r["candidates"]/r["images"] for k,r in pilot["counts"].items()},
        "pilot_confidence":{k:r["confidence"] for k,r in pilot["counts"].items()},
        "features":stats,"quality_probability":describe(p),"near_zero":int((p<=1e-6).sum()),
        "near_one":int((p>=1-1e-6).sum()),"nonfinite":0,
        "pilot_missing":"Raw feature and quality-score distributions not available; only fit scaler moments and confidence aggregates available"}


def evaluate(rows, probs, weight, config, cuts, label):
    from results.E7.round2.soft_nms_dual import apply
    tp_set, sizes, fp_counts = set(),Counter(),Counter()
    scored = []
    with work_progress(f"{label}: postprocess and assign",len(rows),unit="image") as tick:
        for i,(row,quality) in enumerate(zip(rows,probs,strict=True)):
            raw = row["predictions"]
            if weight is None:
                boxes = raw
            else:
                blended = rescore([[b[0],*b[2:]] for b in raw],quality,weight)
                boxes = [[b[0],0,*b[1:]] for b in blended]
            if weight is not None:
                old = sorted(range(len(raw)),key=lambda j:(-raw[j][0],j))
                new = sorted(range(len(boxes)),key=lambda j:(-boxes[j][0],j))
                fp_counts["pre_soft_nms_reordered_images"] += old!=new
                fp_counts["promoted_to_entry"] += sum(a[0]<=.10<b[0] for a,b in zip(raw,boxes,strict=True))
                fp_counts["demoted_from_entry"] += sum(b[0]<=.10<a[0] for a,b in zip(raw,boxes,strict=True))
            kept = apply(boxes,config)
            gt = row["gt"]
            if any(not all(map(math.isfinite,g)) or len(g)!=4 or min(g[2:])<=0 for g in gt):
                raise ValueError("Invalid archived Calibration ground truth")
            matches, fps, duplicates, _ = diagnose(kept,gt)
            sizes.update(size_index(g,cuts) for g in gt)
            tp_set.update((i,g,size_index(gt[g],cuts)) for g in matches)
            for idx, box in kept:
                if idx not in fps:
                    continue
                if not gt:
                    fp_counts["background_fp"] += 1
                elif idx in duplicates:
                    fp_counts["duplicate_fp"] += 1
                else:
                    best = max(overlap(box[2:],g) for g in gt)
                    fp_counts["localization_fp" if 0<best<.50 else "other_positive_fp"] += 1
            scored.append({**row,"predictions":[b for _,b in kept]})
            tick()
    with work_progress(f"{label}: RSNA scoring",len(rows),unit="image") as tick:
        def feed():
            for row in scored:
                yield row
                tick()
        rsna = score(feed(),config["final_confidence_strict_gt"])
    tp,boxes,gt_n=len(tp_set),rsna["submitted_boxes"],sum(sizes.values())
    hit_sizes=Counter(s for _,_,s in tp_set)
    return {"ap":rsna["mean_image_ap"],"ap_by_iou":rsna["mean_image_precision_by_iou"],"tp":tp,
            "fp":boxes-tp,"fn":gt_n-tp,"precision":tp/boxes if boxes else 0.,
            "recall":tp/gt_n,"f1":2*tp/(boxes+gt_n),"predicted_boxes":boxes,
            "scored_images":rsna["scored_images"],"final_scores":describe([b[0] for r in scored for b in r["predictions"]]),
            **{key:fp_counts[key] for key in ("background_fp","duplicate_fp","localization_fp","other_positive_fp",
                "pre_soft_nms_reordered_images","promoted_to_entry","demoted_from_entry")},
            "by_size":{name:{"gt":sizes[i],"tp":hit_sizes[i],"recall":hit_sizes[i]/sizes[i]}
                       for i,name in enumerate(SIZES)}},tp_set


def judge(r, a, policy):
    change = r["ap"]-a["ap"]
    small = r["by_size"]["Small"]["recall"]-a["by_size"]["Small"]["recall"]
    if go(r,a) and small>=-.02:
        return "Go"
    drops = {"overall":a["recall"]-r["recall"],**{
        n:a["by_size"][n]["recall"]-r["by_size"][n]["recall"] for n in SIZES}}
    bg = (r["background_fp"]-a["background_fp"])/a["background_fp"]
    dup = (r["duplicate_fp"]-a["duplicate_fp"])/a["duplicate_fp"]
    caps = all(drops[k] <= v/100 for k,v in policy["conditional_caps_pp"].items())
    c = policy["conditional_AP"]
    if caps and change>=c["delta_ap_min"] and min(bg,dup)<=-c["background_or_duplicate_relative_reduction"]:
        return "Conditional Go: AP"
    c = policy["conditional_complement"]
    if caps and small>=c["small_recall_delta_min"] and change>=c["delta_ap_min"] and bg<=c["background_relative_increase_max"]:
        return "Conditional Go: complement"
    if change>0 or small>0 or min(bg,dup)<0:
        return "Research Value"
    return "No-Go"


def choose(records):
    for state in ("Go","Conditional Go: AP","Conditional Go: complement"):
        options = [r for r in records if r["decision"]==state]
        if options:
            def key(r):
                small=r["by_size"]["Small"]["recall"]
                first=(small,r["ap"]) if state.endswith("complement") else (r["ap"],small)
                return (*first,-r["background_fp"],-r["weight"])
            return max(options,key=key)
    return None


def write(path,value):
    with path.open("x",encoding="utf-8",newline="\n") as f:
        f.write(json.dumps(value,indent=2,ensure_ascii=False,allow_nan=False)+"\n")


def run(args):
    started=perf_counter()
    policy_raw=(HERE/"e1-transfer-protocol.json").read_bytes()
    policy=json.loads(policy_raw)
    pilot_cfg=json.loads((ROOT/"configs/E7-learned-quality.json").read_bytes())
    if policy["weights"]!=pilot_cfg["quality"]["calibration_blend_weights"]:
        raise ValueError("Unexpected candidate grid")
    with work_progress("Overall transfer",8,unit="stage") as tick:
        step=ProgressState("Source verification",8,unit="stage")
        event(step.describe())
        rows,model,arms,pilot,sources=load_inputs(args)
        tick()
        step.update(1,"Verifying")
        event(step.describe())
        probs,shift=features_and_scores(rows,model,pilot)
        tick()
        cuts=json.loads((HERE.parent/"round1/calibration.json").read_bytes())["protocol"]["gt_size_cutoffs"]
        baseline,baseline_hits=evaluate(rows,probs,None,arms["A"],cuts,"A")
        a_saved=json.loads((HERE/"soft_nms_last_summary.json").read_bytes())
        for key in ("ap","ap_by_iou","tp","fp","fn","background_fp","duplicate_fp","by_size"):
            historical=a_saved["results"][-1][key]
            if baseline[key]!=historical:
                raise ValueError(f"Frozen A Calibration parity failed: {key}")
        tick()
        secondary,_=evaluate(rows,probs,None,arms["B"],cuts,"B")
        if secondary["ap"]!=a_saved["results"][0]["ap"]:
            raise ValueError("Frozen B Calibration parity failed")
        tick()
        results=[]
        for i,weight in enumerate(policy["weights"],1):
            arm_start=perf_counter()
            step.update(3+i)
            event(f"Weight {i}/3 | {weight:.2f} | {step.describe()}")
            record,hits=evaluate(rows,probs,weight,arms["A"],cuts,f"w={weight:.2f}")
            gained,lost=hits-baseline_hits,baseline_hits-hits
            results.append({"weight":weight,**record,"gain":len(gained),"loss":len(lost),
                "transitions_by_size":{name:{"gain":sum(s==j for _,_,s in gained),"loss":sum(s==j for _,_,s in lost)}
                                       for j,name in enumerate(SIZES)},
                "delta_vs_a":{k:record[k]-baseline[k] for k in ("ap","recall","fp","background_fp","duplicate_fp","localization_fp")},
                "decision":judge(record,baseline,policy),"cpu_wall_seconds":perf_counter()-arm_start})
            tick()
        selected=choose(results)
        # Conditional eligibility grants only a request for further authorization.
        freeze=selected if selected and selected["decision"]=="Go" else None
        args.output.mkdir(parents=True,exist_ok=False)
        result={"run_id":policy["run_id"],"protocol_sha256":sha(policy_raw),"implementation_sha256":sha(Path(__file__).read_bytes()),
                "sources":sources,"distribution_shift":shift,"calibration":{"A":baseline,"B_descriptive":secondary,"arms":results},
                "eligible":None if selected is None else {"weight":selected["weight"],"decision":selected["decision"]},
                "frozen_weight":None if freeze is None else freeze["weight"],"wall_seconds":perf_counter()-started}
        summary=args.output/"e1-transfer-summary.json"
        write(summary,result)
        if freeze:
            write(args.output/"e1-transfer-freeze.json",{"run_id":policy["run_id"],"weight":freeze["weight"],
                "status":"frozen_calibration_go_pending_holdout_authorization","protocol_sha256":sha(policy_raw),
                "summary_sha256":sha(summary.read_bytes()),"implementation_sha256":result["implementation_sha256"],
                "sources":sources,"inference":arms["A"]})
        tick()
        event(f"Calibration completed; eligible={result['eligible']}; frozen={result['frozen_weight']}")


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("archive","split","pilot","train-csv","output"):
        parser.add_argument("--"+name,type=Path,required=True)
    run(parser.parse_args())
