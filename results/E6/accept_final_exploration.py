"""CPU intake verification. Never runs a model or opens Holdout/Test predictions."""
import csv
import hashlib
import json
import math
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

import numpy as np

from results.E6.run_p1 import HERE, RESULTS, classify, frozen, load_e1, read, trace
from results.E6.run_e5_background_gate import summarize
from results.E6.run_tta_external_cpu import load_flip, outputs
from src.e7_learned_quality import partition
from src.rsna_reference import overlap

ROOT = Path("_inbox/E6")
SPLIT = Path("_inbox/E3/e3_confidence_phase1_v1/private_split.json")


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def digest(v):
    return sha(json.dumps(v, sort_keys=True, allow_nan=False).encode())


def load(z, n):
    return json.loads(z.read(n))


def envelope(z, n, binding=None):
    d = load(z, n)
    assert d["sha256"] == digest(d["data"])
    if binding is not None:
        assert d["binding"] == binding
    return d


def validate_rows(rows, ids, xmax=1024., with_gt=False):
    assert [r["patientId"] for r in rows] == ids
    for r in rows:
        assert set(r) == ({"patientId", "predictions", "gt", "group"} if with_gt else
                          {"patientId", "predictions"})
        assert len(r["predictions"]) <= 300
        for s,c,x,y,w,h in r["predictions"]:
            assert all(map(math.isfinite,(s,x,y,w,h)))
            assert .001 <= s <= 1 and c == 0 and 0 <= x < x+w <= xmax+1e-9 and 0 <= y < y+h <= 1024+1e-9


def replay(rows, packs, cuts, evaluation, reference, trial):
    hits = {}
    for arm,p in packs.items():
        summary,hits[arm],_ = summarize(rows,p,cuts)
        summary["fp_types"] = dict(sum((Counter(classify(q,r["gt"])[1].values())
                                       for q,r in zip(p,rows,strict=True)),Counter()))
        assert summary == evaluation["reports"][arm], arm
    for kind,a,b in (("gains" if trial=="S2" else "gained",trial,reference),
                     ("losses" if trial=="S2" else "lost",reference,trial)):
        assert dict(Counter(str(s) for _,_,s in hits[a]-hits[b])) == evaluation[kind]


def ap_draws(z,name,key,evaluation,metrics):
    state=load(z,name)
    p=state["payload"]
    assert state["sha256"]==digest(p) and p["contract"]["source"]==key
    assert p["done"]==len(p["effects"])==p["contract"]["draws"]==20000 and p["contract"]["seed"]==42
    values=np.asarray(p["effects"])
    assert values.shape==(20000,3) and np.isfinite(values).all()
    for j,k in enumerate(metrics):
        for suffix,q in (("ci95",[.025,.975]),("ci97_5",[.0125,.9875])):
            assert np.allclose(np.quantile(values[:,j],q),evaluation["paired"][k][suffix],rtol=0,atol=1e-12)


def shift(z, src, ev, cuts, policy):
    rows, history = load_e1(Path("_inbox/E3/E3_E1_NMS_Calibration.zip"),SPLIT)
    expected=read(RESULTS/"E6/tta-external-results.json")
    assert src["history"]==history and src["dx"]==8 and src["policy"]==policy
    assert src["flip"]==expected["freeze"]["intake_sha256"]
    smoke=envelope(z,"smoke.json")
    assert smoke["data"]["status"]=="PASS" and smoke["data"]["n"]==16
    key=digest([src,smoke["data"]["runtime"]])
    assert smoke["binding"]==key
    manifest=load(z,"prediction-manifest.json")
    assert manifest["binding"]==key and manifest["images"]==len(rows)
    ids=[r["patientId"] for r in rows]
    predicted=[]
    for offset in range(0,len(rows),16):
        basename=f"batch-{offset//16:03d}.json"
        path=f"predictions/{basename}"
        assert sha(z.read(path))==manifest["batches"][basename]
        pids=ids[offset:offset+16]
        block=envelope(z,path,digest([key,pids]))["data"]
        validate_rows(block,pids,xmax=1008.)
        predicted.extend(block)
    assert len(manifest["batches"])==167
    intake=ROOT/"tta/e6-tta-flip-v14-cpu-intake.zip"
    assert sha(intake.read_bytes())==src["flip"]
    with ZipFile(intake) as bundle,TemporaryDirectory(dir=ROOT) as temp:
        flips=load_flip(bundle,Path(temp)/"calibration","calibration",ids,
                        read(RESULTS/"E6/tta-external-source-receipt.json"))
    packs={k:[] for k in ("S0","S1","S2")}
    counts=Counter()
    from results.E7.round2.soft_nms_last import size_index
    for row,f,p in zip(rows,flips,predicted,strict=True):
        orig,shifted=row["predictions"],p["predictions"]
        a=outputs(orig,f,policy,"A"); b=outputs(orig,f,policy,"T2")
        pool=[(i,box) for i,box in enumerate(orig)
              if b and .05<box[0]<=.10 and max(overlap(box[2:],q[2:]) for _,q in b)<.20]
        edges=[(-v,i,j,box) for i,box in pool for j,q in enumerate(shifted)
               if (v:=overlap(box[2:],q[2:]))>=.50]
        donor=min(edges,key=lambda e:e[:3]) if edges else None
        c=sorted([*b,*([(300+donor[1],donor[3])] if donor else [])],key=lambda x:(-x[1][0],x[0]))
        for k,pred in zip(packs,(a,b,c),strict=True):
            packs[k].append(pred)
        counts["interventions"]+=bool(donor)
        for gt in row["gt"]:
            hi=max((overlap(p[2:],gt) for p in shifted),default=0.)
            base_hi=max((overlap(p[2:],gt) for _,p in b),default=0.)
            s=size_index(gt,cuts)
            counts["shift_candidate_coverage"]+=hi>.5
            counts["shift_candidate_only_vs_S1_output"]+=hi>.5>=base_hi
            for cut,label in ((.5,50),(.65,65)):
                counts[f"shift_only_size_{s}_iou{label}"]+=hi>cut>=base_hi
    assert counts==ev["diagnosis"]
    for arm,k in (("S0","A"),("S1","T2")):
        assert abs(ev["reports"][arm]["ap"]-expected["validation"]["calibration"]["metrics"][k]["ap"])<1e-12
    replay(rows,packs,cuts,ev,"S1","S2")
    ap_draws(z,"bootstrap.json",key,ev,("S2_vs_S1","S2_vs_control","control_vs_S1"))
    return dict(images=len(ids),batches=167,runtime=smoke["data"]["runtime"])


def small(z,src,ev,cuts,policy):
    cfg=read(Path("configs/E7-pilot.json"))
    baseline=read(Path("configs/E0.json"))["rerun"]
    assert src["training"]==cfg["train"] and src["predict"]==cfg["prediction"]
    assert src["init"]==cfg["initial_weights"]["sha256"] and src["cuts"]==cuts
    assert src["split"]==baseline["split_hashes"] and src["labels"]==baseline["source_csv_hashes"]
    raw=Path("_inbox/E5/train_split.csv").read_bytes()
    assert sha(raw)==src["split"]["train_split.csv"]
    split=read(SPLIT)
    old,_=partition(list(csv.DictReader(raw.decode("utf-8-sig").splitlines())),
                    split["calibration"]+split["held_out"],read(Path("configs/E7-learned-quality.json")))
    assert sha((json.dumps(old,ensure_ascii=False,indent=2)+"\n").encode())==src["role_sha"]
    roles=load(z,"roles-private.json"); dev=roles["dev"]; arms=roles["arms"]
    ranked=sorted(old["detector_fit"],key=lambda p:(sha(f"42|fe-small-dev|{p}".encode()),p))
    assert dev==ranked[:1708] and arms["uniform"]==ranked[1708:]
    assert src["roles_sha"]==digest([dev,arms]) and len(arms["small"])==len(arms["uniform"])==13662
    weights=Counter(arms["small"])
    repeats={p for p,n in weights.items() if n==2}
    removed=set(arms["uniform"])-set(weights)
    assert set(weights)<=set(arms["uniform"]) and max(weights.values())==2 and len(repeats)==len(removed)
    assert [p for p in arms["uniform"] if p not in removed]+sorted(
        repeats,key=lambda p:(sha(f"42|repeat|{p}".encode()),p))==arms["small"]
    smoke=load(z,"smoke.json")
    assert smoke["status"]=="PASS"
    arms_out={}; selection={}; reference_rows=None; arm_keys={}; checkpoint_sha={}
    for arm in ("uniform","small"):
        s=load(z,f"{arm}/selection.json")
        history=[envelope(z,f"{arm}/epoch-{i:02d}.json",s["binding"])["data"] for i in range(1,6)]
        assert history==s["history"] and [x["epoch"] for x in history]==list(range(1,6))
        assert all(any(k.startswith("val/") for k in h["metrics"]) and h["train_loss"] for h in history)
        assert sum(x["seconds"] for x in history)<=5400
        best=max(history,key=lambda h:(h["metrics"]["metrics/mAP50-95(B)"],-h["epoch"]))
        assert s["epoch"]==best["epoch"] and best["checkpoint"]!=smoke["checkpoint"]
        arm_keys[arm]=s["binding"];checkpoint_sha[arm]=best["checkpoint"]
        selection[arm]=dict(epoch=best["epoch"],checkpoint=best["checkpoint"],history=history)
        rows=[]
        for offset in range(0,len(dev),16):
            ids=dev[offset:offset+16]
            block=envelope(z,f"{arm}/predictions/batch-{offset//16:03d}.json",
                           digest([s["binding"],best["checkpoint"],ids]))["data"]
            validate_rows(block,ids,with_gt=True)
            rows.extend(block)
        target=[{k:r[k] for k in ("patientId","group","gt")} for r in rows]
        assert reference_rows is None or reference_rows==target
        reference_rows=target
        arms_out[arm]=[trace(r["predictions"],policy)[0] for r in rows]
    key=digest([arm_keys,checkpoint_sha])
    replay(reference_rows,arms_out,cuts,ev,"uniform","small")
    ap_draws(z,"ap-bootstrap.json",key,ev,("small_vs_uniform","small_vs_control","control_vs_uniform"))
    draws=envelope(z,"small-bootstrap-20000.json",key)["data"]["draws"]
    assert len(draws)==20000 and np.isfinite(draws).all()
    assert np.allclose(np.quantile(draws,[.025,.975]),ev["small_ci"],rtol=0,atol=1e-12)
    return dict(fit_exposures_per_arm=len(arms["uniform"]),dev_images=len(dev),repeats=len(repeats),
                removed=len(removed),selection=selection)


def gates(kind,ev):
    base,new=(("S1","S2") if kind=="shift" else ("uniform","small"))
    a,b=ev["reports"][base],ev["reports"][new]
    ci=ev["paired"][f"{new}_vs_{base}"]["ci95"]
    diff={k:b["by_size"][k]["recall"]-a["by_size"][k]["recall"] for k in ("Small","Medium","Large")}
    common=dict(small=diff["Small"]>=.03,medium=diff["Medium"]>=-.05,large=diff["Large"]>=-.05,
                overall=b["recall"]-a["recall"]>=-.01,high=b["high_iou_hits"]>=a["high_iou_hits"],
                background=b["background_fp"]<=1.05*a["background_fp"])
    delta=b["ap"]-a["ap"]
    if kind=="shift":
        return {**common,"ap":delta>=.005,"ci":ci[0]>0,
                "zero_images":b["new_zero_background_images"]<=a["new_zero_background_images"]}
    return {**common,"ap":delta>=-.002,"ap_ci":ci[0]>=-.002,"small_ci":ev["small_ci"][0]>0}


def main():
    cuts=read(HERE.parent/"round1/calibration.json")["protocol"]["gt_size_cutoffs"]
    policy=frozen()[1]["A"]
    tool=ROOT/"rsna-e6-final-exploration-tools-v1.zip"
    tool_sha=sha(tool.read_bytes())
    cache_sha=read(RESULTS/"E3/phase2/manifest.json")["settings"]["cache"]["zip_sha256"]
    for kind,check in (("shift",shift),("small",small)):
        p=ROOT/f"fe-{kind}-v1-intake.zip"
        checksum=sha(p.read_bytes())
        assert checksum==p.with_suffix(".zip.sha256").read_text().split()[0]
        if kind=="shift":
            assert checksum=="2b0cf59de5cedf8c8ce745c69fddb17cfbb2d238f01545f713e4a69c836e2ef5"
        with ZipFile(p) as z:
            report=load(z,"manifest.json")
            names=z.namelist()
            assert z.testzip() is None and len(names)==len(set(names))
            assert set(names)==set(report["files"])|{"manifest.json"} and report["run"]==f"fe-{kind}-v1"
            assert all(sha(z.read(n))==d for n,d in report["files"].items())
            src=load(z,"source-preflight.json")
            assert src["cache"]==cache_sha and src["tool"]==load(z,"tool.json")["sha256"]==tool_sha
            ev=load(z,"evaluation.json")
            evidence=check(z,src,ev,cuts,policy)
            assert gates(kind,ev)==ev["gates"] and ev["status"]=="stop"
            result=dict(run=report["run"],sha256=checksum,members=len(names),evidence=evidence,
                        evaluation=ev,timings=load(z,"timings.json"))
            path=ROOT/f"fe-{kind}-audit.json"
            if path.exists():
                assert read(path)==result
            else:
                with path.open("x",encoding="utf-8") as stream:
                    json.dump(result,stream,indent=2,ensure_ascii=False,allow_nan=False)
            print(kind,"PASS archive, binding, CPU metrics, CI receipts and frozen gates",flush=True)


if __name__=="__main__":
    main()
