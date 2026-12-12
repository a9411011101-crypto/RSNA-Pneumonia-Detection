"""One locked E6 CPU pilot. Emits aggregate evidence only."""
import argparse
import io
import json
import time
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile

import numpy as np
from scipy.special import expit
from sklearn.linear_model import LogisticRegression, Ridge
from sklearn.metrics import average_precision_score
from sklearn.preprocessing import StandardScaler

from results.E7.round2.soft_nms_last import linear_trace
from src.e6_roi_pilot import CONFIG, budget, detection, quality_records, read, recall_budget
from src.e7_learned_quality import FEATURES
from src.progress import stage, work_progress
from src.rsna_ap import IOU_THRESHOLDS, score


def monotone(probabilities):
    return np.minimum.accumulate(probabilities,axis=1)


def pilot(path):
    start=time.perf_counter()
    digest=lambda raw:sha256(raw).hexdigest()
    assert digest(path.read_bytes())==path.with_suffix(".zip.sha256").read_text().split()[0]
    root=Path(__file__).resolve().parent
    inventory=read(root/"multi-iou-inventory.json")
    cuts=read(root.parent/"E7/round1/calibration.json")["protocol"]["gt_size_cutoffs"]
    policy=read(CONFIG.parent/"E7-pilot.json")["quality"]
    with stage("Source verification and feature rebuild"), ZipFile(path) as z:
        roles=("quality_fit","quality_dev")
        rows={}
        records={}
        for role in roles:
            raw=z.read(f"proxy/{role}/predictions.jsonl")
            assert digest(raw)==inventory[role]["prediction_sha256"]
            rows[role]=[json.loads(line) for line in raw.splitlines()]
            assert len(rows[role])==len({r["patientId"] for r in rows[role]})==inventory[role]["images"]
            records[role]=quality_records(rows[role],cuts,role)
            assert len(records[role])==inventory[role]["boxes"]
        fit,dev=(records[k] for k in roles)
        assert not {r["patientId"] for r in rows[roles[0]]}&{r["patientId"] for r in rows[roles[1]]}
        with ZipFile(io.BytesIO(z.read("proxy/e7-quality-pilot-v1.2-results.zip"))) as prior:
            old=read_json(prior,"quality/summary.json")
            raw_model=prior.read("quality/full.json")
            assert digest(raw_model)==old["results"]["full"]["model_sha256"]
            frozen=json.loads(raw_model)
    f,d=(np.array([r["features"] for r in values]) for values in (fit,dev))
    assert frozen["features"]==inventory["features"]==list(FEATURES)
    assert np.isfinite(f).all() and np.isfinite(d).all()
    original=np.array([r["box"][0] for r in dev])
    y=np.array([r["tp"] for r in dev],bool)
    high=np.array([r["high_iou_tp"] for r in dev],bool)
    bg=np.array([r["kind"]=="Background" for r in dev])
    small=np.array([r["small"] for r in dev])
    low=(original>.05)&(original<=.10)
    overlap=np.array([r["iou"] for r in fit])
    dev_overlap=np.array([r["iou"] for r in dev])
    quality={"Q0":original,"Q1":expit(((d-frozen["mean"])/frozen["scale"])@frozen["coefficients"]+frozen["intercept"])}
    truth=rows["quality_dev"]
    assert abs(average_precision_score(y,quality["Q1"])-old["results"]["full"]["classification"]["candidate_average_precision"])<1e-12
    precache={}
    for name,oldname in (("Q0","raw"),("Q1","full")):
        triplet=detection(truth,quality[name],cuts,{**policy,"pilot_blend":0. if name=="Q0" else .10})
        det=triplet[0]
        baseline=old["results"][oldname]["operating_point"]
        assert all(det[k]==baseline[k] for k in ("tp","fp","fn"))
        assert det["fp_types"]["Background"]==baseline["background_fp"]
        precache[name]=triplet
    with stage("Fit Q2 and Q3 on quality-fit"):
        scaler=StandardScaler().fit(f)
        x,xdev=scaler.transform(f),scaler.transform(d)
        ridge=Ridge(alpha=1).fit(x,overlap)
        quality["Q2"]=np.clip(ridge.predict(xdev),0,1)
        heads=[]
        with work_progress("Logistic heads",8,unit="IoU") as tick:
            for threshold in IOU_THRESHOLDS:
                model=LogisticRegression(C=1,solver="lbfgs",max_iter=500).fit(x,overlap>threshold)
                if model.n_iter_[0]>=500:
                    raise ValueError("Locked head failed convergence")
                heads.append(model.predict_proba(xdev)[:,1])
                tick()
        uncorrected=np.column_stack(heads)
        corrected=monotone(uncorrected)
        assert np.all(np.diff(corrected,axis=1)<=0)
        quality["Q3"]=corrected.mean(axis=1)
    report,hits,per_image={},{},{}
    op={name:(original if name=="Q0" else .90*original+.10*q) for name,q in quality.items()}
    with work_progress("Evaluate fixed arms",4,unit="arm") as tick:
        for name,q in quality.items():
            det,hits[name],_=precache[name] if name in precache else detection(truth,q,cuts,policy)
            report[name]={"detection":det,"candidate_ap":average_precision_score(y,q),
                          "high_iou_candidate_ap":average_precision_score(high,q),
                          "candidate_ap_by_geometry_iou":{f"{t:.2f}":average_precision_score(dev_overlap>t,q) for t in IOU_THRESHOLDS},
                          "budget":{str(p):budget(y[low],q[low],bg[low],p,small=small[low]) for p in (.05,.10)},
                          "fixed_recall":{str(p):recall_budget(y[low],q[low],bg[low],p) for p in (.80,.90)}}
            offset=0
            values=[]
            for r in truth:
                boxes=r["predictions"]
                ranked=[[float(v),*b[1:]] for v,b in zip(op[name][offset:offset+len(boxes)],boxes,strict=True)]
                offset+=len(boxes)
                kept,_=linear_trace(ranked,.10,.05,.50)
                values.append(score(iter([{**r,"predictions":[b for _,b in kept]}]),.05)["mean_image_ap"] if kept or r["gt"] else np.nan)
            per_image[name]=np.array(values)
            assert np.isclose(np.nanmean(values),det["ap"],rtol=0,atol=1e-12)
            tick()
    idx=np.array([r["image"] for r in dev])
    groups=[np.array([i for i,r in enumerate(truth) if r["group"]==g]) for g in sorted({r["group"] for r in truth})]
    rng=np.random.default_rng(42)
    draws={name:[[],[]] for name in ("Q2","Q3")}
    with work_progress("Paired patient bootstrap",1000,unit="draw") as tick:
        for _ in range(1000):
            sample=np.concatenate([rng.choice(g,len(g),replace=True) for g in groups])
            w=np.bincount(sample,minlength=len(truth))[idx][low]
            baseline=budget(y[low],quality["Q1"][low],bg[low],.05,w)
            for name,(ap,tail) in draws.items():
                ap.append(float(np.nanmean(per_image[name][sample])-np.nanmean(per_image["Q1"][sample])))
                other=budget(y[low],quality[name][low],bg[low],.05,w)
                if baseline and other:
                    tail.append(other["recall"]-baseline["recall"])
            tick()
    intervals={name:{metric:{"n":len(v),"ci95":np.quantile(v,[.025,.975]).tolist(),
                  "ci975":np.quantile(v,[.0125,.9875]).tolist()} for metric,v in zip(("ap","tail"),pair,strict=True)}
                  for name,pair in draws.items()}
    transitions={}
    for name in ("Q1","Q2","Q3"):
        transitions[name]={}
        for base in ("Q0","Q1"):
            added,lost=hits[name]-hits[base],hits[base]-hits[name]
            transitions[name][base]={"gain":len(added),"loss":len(lost),
                                   "by_size":[[sum(r[2]==i for r in group) for group in (added,lost)] for i in range(3)]}
    a,b,c=(report[k] for k in ("Q0","Q1","Q3"))
    a0,c0=a["detection"],c["detection"]
    guard={"overall":c0["recall"]>=a0["recall"]-.01,"small":c0["size"]["Small"]["recall"]>=a0["size"]["Small"]["recall"]-.02,
           "background":c0["fp_types"]["Background"]<=1.05*a0["fp_types"]["Background"]}
    lo,hi=(r["budget"]["0.05"] for r in (b,c))
    gain=hi["hits"]-lo["hits"]
    ci=intervals["Q3"]
    research=bool(all(guard.values()) and sum(y&low)>=20 and sum(bg&low)>=20 and sum(small&low)>=10
                  and gain>=3 and 10*gain>=lo["true_positives"] and ci["tail"]["n"]>=950 and ci["tail"]["ci975"][0]>0
                  and c0["ap"]-a0["ap"]>=-.002)
    competition=bool(all(guard.values()) and c0["ap"]-a0["ap"]>=.005 and ci["ap"]["n"]>=950 and ci["ap"]["ci975"][0]>0
                     and sum(high)>=20 and c["high_iou_candidate_ap"]-b["high_iou_candidate_ap"]>=.010)
    return {"source_sha256":digest(path.read_bytes()),"seconds":time.perf_counter()-start,
            "arms":report,"transitions":transitions,"intervals_vs_Q1":intervals,
            "raw_monotonic_violations":int((np.diff(uncorrected,axis=1)>0).any(axis=1).sum()),
            "corrected_monotonic_violations":0,"low_counts":[int(sum(v&low)) for v in (y,bg,small)],
            "guards":guard,"research":research,"competition":competition}


def read_json(z,name):
    return json.loads(z.read(name))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("zip",type=Path)
    parser.add_argument("output",type=Path)
    opts=parser.parse_args()
    with opts.output.open("x",encoding="utf8") as f:
        json.dump(pilot(opts.zip),f,indent=2,allow_nan=False)
        f.write("\n")
