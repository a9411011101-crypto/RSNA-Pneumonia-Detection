"""Fixed, exploratory E6 flip consistency. No model fitting."""
import argparse
import json
import math
from pathlib import Path

import numpy as np

from src.dataset import sha256, write_json
from src.e6_roi_pilot import CONFIG, budget, candidate_metrics, detection, load_inputs, quality_records, read, stage_images
from src.e7_quality_pilot import cuda_runtime, current_detector, immutable, infer
from src.progress import event, stage, work_progress
from src.rsna_reference import overlap
from src.rsna_ap import score


def inverse(box):
    s,c,x,y,w,h = box
    return [s,c,1024-x-w,y,w,h]


def match(original, flipped, *, include_source_index=False):
    flipped = [inverse(b) for b in flipped]
    ious = [[overlap(a[2:],b[2:]) if a[1]==b[1] else 0. for b in flipped] for a in original]
    edges = sorted((-v,i,j) for i,row in enumerate(ious) for j,v in enumerate(row) if v>=.50)
    pairs, used = {},set()
    for neg,i,j in edges:
        if i not in pairs and j not in used:
            pairs[i]=(j,-neg)
            used.add(j)
    features=[]
    for i,(s,_,x,y,w,h) in enumerate(original):
        best=max(ious[i],default=0.)
        if i not in pairs:
            features.append({"r":0.,"any_iou":best,"paired":False,"competition":best>=.50})
            continue
        j,v=pairs[i]
        q,_,u,z,fw,fh=flipped[j]
        features.append({"r":v*math.sqrt(min(s,q)/max(s,q)), "paired":True,"any_iou":best,
                         "paired_iou":v,"score_delta":q-s,
                         "center_dx":(u+fw/2-x-w/2)/w,"center_dy":(z+fh/2-y-h/2)/h,
                         "log_width":math.log(fw/w),"log_height":math.log(fh/h),
                         "neighbors":sum(k>=.5 for k in ious[i]),
                         "stronger_neighbors":sum(k>=.5 and b[0]>s for k,b in zip(ious[i],flipped))})
        if include_source_index:
            features[-1]["flip_index"] = j
    return features


def arms(score, stability):
    return {"T0":score,"T1":.95*score+.025,"T2":.95*score+.05*stability}


def smoke_differences(expected, actual):
    """Check ordered parity. Geometry-only realignment is diagnostic."""
    report = []
    if len(expected)!=len(actual):
        report.append({"expected_images":len(expected),"actual_images":len(actual)})
    for index,(old,new) in enumerate(zip(expected,actual)):
        a,b = old["predictions"],new["predictions"]
        same_id = old["patientId"] == new["patientId"]
        same_count = len(a) == len(b)
        ordered = same_count and np.allclose(a,b,rtol=0,atol=1e-5)
        if same_id and ordered:
            continue
        row = {"index":index,"id_matches":same_id,"expected_boxes":len(a),"actual_boxes":len(b)}
        if same_id and a and b:
            edges = sorted((-overlap(x[2:],y[2:]),i,j) for i,x in enumerate(a)
                           for j,y in enumerate(b) if x[1]==y[1])
            pairs, left, right = [],set(),set()
            for neg,i,j in edges:
                if neg<0 and i not in left and j not in right:
                    pairs.append((i,j,-neg))
                    left.add(i)
                    right.add(j)
            row["geometry_pairs"] = len(pairs)
            row["reordered_pairs"] = sum(i!=j for i,j,_ in pairs)
            row["ordered_max_conf_delta"] = max(abs(x[0]-y[0]) for x,y in zip(a,b))
            row["ordered_max_xywh_delta"] = max(abs(v-w) for x,y in zip(a,b) for v,w in zip(x[2:],y[2:]))
            if pairs:
                row.update(min_paired_iou=min(v for _,_,v in pairs),
                           paired_max_conf_delta=max(abs(a[i][0]-b[j][0]) for i,j,_ in pairs),
                           paired_max_xywh_delta=max(abs(v-w) for i,j,_ in pairs
                                                     for v,w in zip(a[i][2:],b[j][2:])))
        report.append(row)
    return report


def main(project, output, work, smoke_only=False):
    from PIL import Image
    import torch
    if not torch.cuda.is_available() or "T4" not in torch.cuda.get_device_name(0):
        raise RuntimeError("Use Colab Tesla T4")
    proxy=project/"E7/learned-quality/e7-quality-pilot-v1.2"
    with stage("Original roles and checkpoint"):
        rows,_,historical,source,roles,cache=load_inputs(project,proxy/"e7-quality-pilot-v1.2-results.zip")
        rows=rows["quality_dev"]
        weight,stats=current_detector(proxy)
        if stats["checkpoint_sha256"]!="6d9ec9038f78339b0198063cfa1e621ddcd81c961881ca7757de7e16c81e6532":
            raise ValueError("Frozen epoch 5 checkpoint differs")
        config=read(CONFIG.parent/"E7-pilot.json")
        historical_runtime=read(proxy/"quality_dev/predictions_manifest.json")["settings"]
        if historical_runtime["inference"]!=config["prediction"] or historical_runtime["coordinates"]!="1024px XYWH":
            raise ValueError("Historical inference or coordinate contract differs")
        runtime=cuda_runtime(config)
        from importlib.metadata import version
        runtime["torchvision"]=version("torchvision")
        event(f"Archived runtime={historical_runtime['runtime']} | current={runtime} | inference={config['prediction']}")
        policy={**config["quality"],"pilot_blend":1.}
        cuts=read(CONFIG.parents[1]/"results/E7/round1/calibration.json")["protocol"]["gt_size_cutoffs"]
        records=quality_records(rows,cuts,"quality_dev")
        s=np.array([r["box"][0] for r in records])
        base,_,_=detection(rows,s,cuts,policy)
        if len(rows)!=1067 or len(s)!=22599 or (base["tp"],base["fp"],base["fn"])!=(99,111,290):
            raise ValueError("T0 historical parity differs")
        ids=[r["patientId"] for r in rows]
    output.mkdir(parents=True,exist_ok=True)
    work.mkdir(parents=True,exist_ok=True)
    immutable(output/"identity.json",{"source":source,"roles":roles,"cache":cache,"weights":stats["checkpoint_sha256"],
                                       "implementation":sha256(Path(__file__)), "runtime":runtime,
                                       "tool_manifest":sha256(CONFIG.parents[1]/"tool-manifest.json")})
    images=stage_images(project,work,ids,cache)
    meta={r["patientId"]:(r["group"],r["gt"]) for r in rows}
    fliproot=work/"flipped"
    folder=fliproot/"images/train"
    folder.mkdir(parents=True,exist_ok=True)
    predict=infer(fliproot,weight,meta,config)
    original_root=work/"identity-smoke/images/train"
    original_root.mkdir(parents=True,exist_ok=True)
    import shutil
    marker=output/"identity-smoke.json"
    if not marker.exists():
        sample=rows[:32]
        for r in sample:
            pid=r["patientId"]
            shutil.copyfile(images/f"{pid}.png",original_root/f"{pid}.png")
        predict_original=infer(work/"identity-smoke",weight,meta,config)
        actual=predict_original(ids[:16])+predict_original(ids[16:32])
        differences=smoke_differences(sample,actual)
        report={"batch_sizes":[16,16],"rtol":0,"atol":1e-5,"differences":differences,
                "archived_runtime":historical_runtime["runtime"],"runtime":runtime}
        write_json(output/"identity-smoke-diagnostics.json",report)
        if differences:
            event(f"Smoke differs in {len(differences)}/32 images | first differences: {differences[:3]}")
            raise ValueError("Original view Smoke differs from archive; see identity-smoke-diagnostics.json")
        immutable(marker,{"verified_images":32})
    if smoke_only:
        event("Original view Smoke passed | no flipped inference")
        return
    all_features=[]
    from time import perf_counter
    start=perf_counter()
    new_batches=0
    with work_progress("Flip inference / verified Resume",67) as tick:
        for offset in range(0,len(ids),16):
            batch=ids[offset:offset+16]
            path=output/f"batch-{offset//16:03d}.json"
            receipt=path.with_suffix(".sha.json")
            if receipt.exists():
                if read(receipt)!={"sha256":sha256(path),"ids":batch}:
                    raise ValueError("Committed flip batch differs")
                data=read(path)
            else:
                for pid in batch:
                    with Image.open(images/f"{pid}.png") as img:
                        img.transpose(Image.Transpose.FLIP_LEFT_RIGHT).save(folder/f"{pid}.png")
                data=predict(batch)
                if [r["patientId"] for r in data]!=batch:
                    raise ValueError("Flip image order differs")
                immutable(path,data)
                immutable(receipt,{"sha256":sha256(path),"ids":batch})
                new_batches+=1
                if new_batches==2 and (perf_counter()-start)/2*67>900:
                    raise RuntimeError("Flip smoke extrapolates past 15 minutes; receipts preserved")
            for original,other in zip(rows[offset:offset+16],data,strict=True):
                if original["patientId"]!=other["patientId"]:
                    raise ValueError("Cached flip IDs differ")
                all_features.extend(match(original["predictions"],other["predictions"]))
            tick(images=min(offset+16,len(ids)),new_batches=new_batches)
    evaluate(rows,records,all_features,s,policy,cuts,output)


def evaluate(rows,records,features,s,policy,cuts,output):
    from sklearn.metrics import average_precision_score
    y=np.array([r["tp"] for r in records],dtype=bool)
    hi=np.array([r["high_iou_tp"] for r in records],dtype=bool)
    low=(.05<s)&(s<=.10)
    bg=np.array([r["kind"]=="Background" for r in records])
    small=np.array([r["small"] for r in records])
    scores=arms(s,np.array([r["r"] for r in features]))
    summary={}
    per_image={}
    from results.E7.round2.soft_nms_last import linear_trace
    for name,q in scores.items():
        det,_,_=detection(rows,q,cuts,policy)
        summary[name]={"candidate":candidate_metrics(y,q,include_roc=True),"high_ap":average_precision_score(hi,q),
                       "detection":det,"budget":{str(rate):budget(y[low],q[low],bg[low],rate,small=small[low]) for rate in (.05,.10)}}
        groups = {"low":low,"small_vs_background":small|bg}
        for kind in ("Duplicate","Localization"):
            groups[kind]=y|np.array([r["kind"]==kind for r in records])
        for label in ("Normal","No Lung Opacity / Not Normal"):
            groups[label]=y|(bg&np.array([rows[r["image"]]["group"]==label for r in records]))
        summary[name]["subgroups"]={k:candidate_metrics(y[m],q[m]) for k,m in groups.items()}
        vals=[]
        pos=0
        for row in rows:
            n=len(row["predictions"])
            boxes=[[float(v),*b[1:]] for v,b in zip(q[pos:pos+n],row["predictions"],strict=True)]
            pos+=n
            kept,_=linear_trace(boxes,.10,.05,.50)
            vals.append(score(iter([{**row,"predictions":[b for _,b in kept]}]),.05)["mean_image_ap"] if kept or row["gt"] else np.nan)
        per_image[name]=np.array(vals)
    for name, values in per_image.items():
        if not np.isclose(np.nanmean(values),summary[name]["detection"]["ap"],rtol=0,atol=1e-12):
            raise ValueError("Per-image AP does not reproduce")
    rng=np.random.default_rng(42)
    groups=[np.array([i for i,r in enumerate(rows) if r["group"]==g]) for g in sorted({r["group"] for r in rows})]
    indices=np.array([r["image"] for r in records])
    draws=[[],[]]
    with work_progress("Paired stratified bootstrap",1000,unit="draw") as tick:
        for _ in range(1000):
            sample=np.concatenate([rng.choice(g,len(g),replace=True) for g in groups])
            w=np.bincount(sample,minlength=len(rows))[indices][low]
            pair=[budget(y[low],scores[k][low],bg[low],.05,w) for k in ("T0","T2")]
            if all(pair):
                draws[0].append(pair[1]["recall"]-pair[0]["recall"])
            draws[1].append(float(np.nanmean(per_image["T2"][sample])-np.nanmean(per_image["T0"][sample])))
            tick()
    ci=[{"n":len(d),"ci95":np.quantile(d,[.025,.975]).tolist(),"ci975":np.quantile(d,[.0125,.9875]).tolist()} if d else {"n":0} for d in draws]
    a,b,c=(summary[k] for k in ("T0","T1","T2"))
    d0,d1,d2=(r["detection"] for r in (a,b,c))
    gain=d2["ap"]-d0["ap"]
    safe=(d2["recall"]>=d0["recall"]-.01 and d2["size"]["Small"]["recall"]>=d0["size"]["Small"]["recall"]-.02
          and d2["fp_types"]["Background"]<=1.05*d0["fp_types"]["Background"])
    low_a,low_b,low_c=(r["budget"]["0.05"] for r in (a,b,c))
    research=bool(safe and all((low_a,low_b,low_c)) and sum(y&low)>=20 and sum(bg&low)>=20 and sum(small&low)>=10
                  and low_c["hits"]-low_a["hits"]>=3 and 10*(low_c["hits"]-low_a["hits"])>=low_a["true_positives"]
                  and low_c["hits"]>low_b["hits"] and ci[0]["n"]>=950 and ci[0]["ci975"][0]>0 and gain>=-.002)
    competition=bool(safe and gain>=.005 and ci[1]["n"]>=950 and ci[1]["ci975"][0]>0 and d2["ap"]>d1["ap"]
                     and sum(hi)>=20 and c["high_ap"]-a["high_ap"]>=.010 and c["candidate"]["ap"]>=a["candidate"]["ap"]-.010)
    paired=np.array([r["paired"] for r in features])
    immutable(output/"summary.json",{"arms":summary,"intervals":ci,"research":research,"competition":competition,"guards":bool(safe),
                                      "paired_background":int(sum(bg&paired)), "unpaired_tp":int(sum(y&~paired)),
                                      "unpaired_small_tp":int(sum(small&~paired))})
    immutable(output/"private-consistency.json",features)
    event(f"Exploratory only | research={research} competition={competition}")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("project","output","work"):
        parser.add_argument("--"+name,type=Path,required=True)
    parser.add_argument("--smoke-only",action="store_true")
    main(**vars(parser.parse_args()))
