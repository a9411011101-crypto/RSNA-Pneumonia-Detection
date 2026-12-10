"""Read-only CPU audit of existing TTA v1.1 receipts."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
from zipfile import ZipFile

import numpy as np

from src.e6_roi_pilot import CONFIG, budget, detection, quality_records, read
from src.e6_tta import arms, match
from src.progress import work_progress
from src.rsna_ap import score


def audit(path):
    digest=lambda raw:sha256(raw).hexdigest()
    package_sha=digest(path.read_bytes())
    assert path.with_suffix(".zip.sha256").read_text().split()[0]==package_sha
    with ZipFile(path) as z:
        manifest=json.loads(z.read("export-manifest.json"))
        entries=manifest["files"]
        assert manifest["run"]=="e6-tta-pilot-v1.1"
        assert len(z.namelist())==len(entries)+1 and set(z.namelist())==set(entries)|{"export-manifest.json"}
        for name,info in entries.items():
            raw=z.read(name)
            assert digest(raw)==info["sha256"] and len(raw)==info["bytes"]
        prior=read(CONFIG.parents[1]/"results/E6/tta-v11-summary.json")
        for name in ("summary.json","identity-smoke-diagnostics.json"):
            assert digest(z.read("tta/"+name))==prior["sha256"][name]
        identity=json.loads(z.read("tta/identity.json"))
        assert identity["weights"]=="6d9ec9038f78339b0198063cfa1e621ddcd81c961881ca7757de7e16c81e6532"
        assert json.loads(z.read("tta/identity-smoke.json"))["verified_images"]==32
        assert any(n.startswith("tta/logs/") for n in entries)
        raw=z.read("original/predictions.jsonl")
        source=identity["source"]["quality_dev"]
        assert digest(raw)==source["predictions_sha256"]
        assert digest(z.read("original/predictions_manifest.json"))==source["manifest_sha256"]
        rows=[json.loads(line) for line in raw.splitlines()]
        assert len(rows)==len({r["patientId"] for r in rows})==1067
        saved=json.loads(z.read("tta/private-consistency.json"))
        features=[]
        with work_progress("Verify and replay 67 flip batches",67) as tick:
            for i in range(67):
                batch=f"tta/batch-{i:03d}"
                payload=z.read(batch+".json")
                before=rows[i*16:(i+1)*16]
                after=json.loads(payload)
                ids=[r["patientId"] for r in before]
                assert json.loads(z.read(batch+".sha.json"))=={"ids":ids,"sha256":digest(payload)}
                assert [r["patientId"] for r in after]==ids
                for a,b in zip(before,after,strict=True):
                    assert (a["group"],a["gt"])==(b["group"],b["gt"])
                    features.extend(match(a["predictions"],b["predictions"]))
                tick()
        assert len(features)==len(saved)==22599
        for a,b in zip(features,saved,strict=True):
            assert a.keys()==b.keys()
            assert all(np.isclose(a[k],v,rtol=0,atol=1e-12) for k,v in b.items())
    cuts=read(CONFIG.parents[1]/"results/E7/round1/calibration.json")["protocol"]["gt_size_cutoffs"]
    policy={**read(CONFIG.parent/"E7-pilot.json")["quality"],"pilot_blend":1.}
    rec=quality_records(rows,cuts,"quality_dev")
    raw=np.array([r["box"][0] for r in rec])
    y=np.array([r["tp"] for r in rec],bool)
    bg=np.array([r["kind"]=="Background" for r in rec])
    small=np.array([r["small"] for r in rec])
    low=(raw>.05)&(raw<=.1)
    paired=np.array([f["paired"] for f in features])
    stability=np.array([f["r"] for f in features])
    area=np.array([r["box"][4]*r["box"][5] for r in rec])
    index=np.array([r["image"] for r in rec])
    qs=arms(raw,stability)
    hits, background, vals, high, matched_raw={},{},{},{},{}
    for name,q in qs.items():
        d,hits[name],selected=detection(rows,q,cuts,policy)
        assert d==prior["arms"][name]["detection"]
        background[name]={(i,j) for i,r in enumerate(rows) if not r["gt"] for j in selected[i]}
        vals[name],high[name],matched_raw[name]=[],set(),{}
        offset=0
        from results.E7.round2.soft_nms_last import linear_trace
        from src.run import box_assignments
        import math
        for i,r in enumerate(rows):
            boxes=r["predictions"]
            ranked=[[float(v),*b[1:]] for v,b in zip(q[offset:offset+len(boxes)],boxes,strict=True)]
            offset+=len(boxes)
            kept,_=linear_trace(ranked,.10,.05,.50)
            from results.E7.round2.e1_transfer_complement import classify
            matched_raw[name].update({(i,g):boxes[j][0] for g,j in classify(kept,r["gt"])[0].items()})
            for _,g,_ in box_assignments([(b[0],b[2:]) for _,b in kept],r["gt"],math.nextafter(.65,1.)):
                if g is not None: high[name].add((i,g))
            vals[name].append(score(iter([{**r,"predictions":[b for _,b in kept]}]),.05)["mean_image_ap"] if kept or r["gt"] else np.nan)
        vals[name]=np.array(vals[name])
        assert np.isclose(np.nanmean(vals[name]),d["ap"],rtol=0,atol=1e-12)
    transitions={}
    for base in ("T0","T1"):
        transitions[base]={}
        for label,sets in (("TP",hits),("background",background),("high_iou_tp",high)):
            add=sets["T2"]-sets[base]
            loss=sets[base]-sets["T2"]
            transitions[base][label]={"gain":len(add),"loss":len(loss)}
            if label=="TP":
                transitions[base][label]["by_size"]=[[sum(t[2]==i for t in a) for a in (add,loss)] for i in range(3)]
                transitions[base][label]["low_confidence"]=[
                    sum(.05<matched_raw[arm][i,g]<=.10 for i,g,_ in group)
                    for arm,group in (("T2",add),(base,loss))]
    rng=np.random.default_rng(42)
    groups=[np.array([i for i,r in enumerate(rows) if r["group"]==g]) for g in sorted({r["group"] for r in rows})]
    ap,tail=[],[]
    with work_progress("T2 vs T1 patient-level bootstrap",1000,unit="draw") as tick:
        for _ in range(1000):
            sample=np.concatenate([rng.choice(g,len(g),replace=True) for g in groups])
            w=np.bincount(sample,minlength=len(rows))[index][low]
            ap.append(float(np.nanmean(vals["T2"][sample])-np.nanmean(vals["T1"][sample])))
            pair=[budget(y[low],qs[k][low],bg[low],.05,w) for k in ("T1","T2")]
            if all(pair): tail.append(pair[1]["recall"]-pair[0]["recall"])
            tick()
    intervals={k:{"n":len(v),"ci95":np.quantile(v,[.025,.975]).tolist(),
                   "ci975":np.quantile(v,[.0125,.9875]).tolist()} for k,v in (("ap",ap),("tail",tail))}
    def describe(mask):
        f=[x for x,keep in zip(features,mask) if keep]
        return {"n":len(f),"paired":int(paired[mask].sum()),"median_raw":float(np.median(raw[mask])),
                "median_area":float(np.median(area[mask])),"median_r":float(np.median(stability[mask])),
                "median_pair_iou":float(np.median([x["paired_iou"] for x in f if x["paired"]])),
                "median_competitors":float(np.median([x["stronger_neighbors"] for x in f if x["paired"]])),
                "unpaired_competing":sum(x.get("competition",False) for x in f)}
    return {"zip_sha256":package_sha,"members":len(entries)+1,"log_files":sum(n.startswith("tta/logs/") for n in entries),
            "transitions":transitions,"intervals":intervals,
            "strata":{k:describe(m) for k,m in (("low_tp",low&y),("low_background",low&bg),
                    ("low_small",low&small),("all_tp",y),("background",bg))}}


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("zip",type=Path)
    p.add_argument("output",type=Path)
    a=p.parse_args()
    result=audit(a.zip)
    a.output.write_text(json.dumps(result,indent=2)+"\n",encoding="utf8")
    print(json.dumps(result))
