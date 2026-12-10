"""Frozen-model diagnostics. All outputs remain private."""
import argparse
import json
from pathlib import Path
from zipfile import ZipFile

import numpy as np
from sklearn.metrics import precision_recall_curve
from scipy.special import expit

from scripts.package_e6_roi_supplement import Progress, verify_archive
from src.e6_roi_pilot import CONFIG, budget, candidate_metrics, detection, quality_records, read, selected_fit
from src.progress import work_progress


def diagnose(path, out):
    with out.with_suffix(".log").open("a", encoding="utf8") as log, Progress(out.parent, path.parent, log) as progress:
        verify_archive(path, progress)
    config = read(CONFIG)
    cuts = read(CONFIG.parents[1]/"results/E7/round1/calibration.json")["protocol"]["gt_size_cutoffs"]
    policy = read(CONFIG.parent/"E7-pilot.json")["quality"]
    roles = ("quality_fit", "quality_dev")
    with ZipFile(path) as z:
        rows = {r:[json.loads(line) for line in z.read(f"proxy/{r}/predictions.jsonl").splitlines()] for r in roles}
        fit, dev = (quality_records(rows[r], cuts, r) for r in roles)
        fit = [fit[i] for i in selected_fit(fit, config["seed"], config["fit_negative_limit"])]
        records = fit + dev
        archived_index = json.loads(z.read("roi/features/index.json"))
        for actual, saved in zip(records, archived_index, strict=True):
            if ({k:v for k,v in actual.items() if k not in ("features","iou")} !=
                {k:v for k,v in saved.items() if k not in ("features","iou")}
                or not np.allclose(actual["features"],saved["features"],rtol=1e-10,atol=1e-12)
                or not np.isclose(actual["iou"],saved["iou"],rtol=1e-10,atol=1e-12)):
                raise ValueError("Original ROI index differs")
        records = archived_index
        fit,dev = records[:len(fit)],records[len(fit):]
        if len(records)!=30654:
            raise ValueError("Original ROI index differs")
        chunks = []
        import hashlib, io
        with work_progress("Verify aligned embedding batches",479) as tick:
            for i in range(479):
                key = f"roi/features/batch-{i:05d}"
                marker = json.loads(z.read(key+".json"))
                keys = [r["key"] for r in records[i*64:(i+1)*64]]
                digest = hashlib.sha256((json.dumps(keys,separators=(",",":"))+"\n").encode()).hexdigest()
                data = np.load(io.BytesIO(z.read(key+".npy")),allow_pickle=False)
                if marker["keys_sha256"]!=digest or data.dtype!=np.float32 or data.shape!=(len(keys),512) or not np.isfinite(data).all():
                    raise ValueError("Embedding order or values differ")
                chunks.append(data)
                tick()
        embeddings = np.concatenate(chunks)
        label = np.array([r["tp"] for r in records],dtype=bool)
        orig = np.array([r["features"] for r in records])
        results, hits, scores = {}, {}, {}
        for arm, matrix in zip("ABC",(orig,np.column_stack((orig,embeddings)),embeddings),strict=True):
            model = json.loads(z.read(f"roi/lr-{arm}.json"))
            normalized = (matrix-model["mean"])/model["scale"]
            contributions = normalized*np.asarray(model["coefficients"])
            score = expit(contributions.sum(axis=1)+model["intercept"])
            scores[arm] = score[len(fit):]
            results[arm] = {}
            results[arm]["feature_diagnostics"] = {
                "fit_scale_range":[min(model["scale"]),max(model["scale"])],
                "coefficients":model["coefficients"],
                "fit_zero_variance":int((matrix[:len(fit)].std(axis=0)==0).sum()),
                "dev_zero_variance":int((matrix[len(fit):].std(axis=0)==0).sum()),
            }
            for role, sl in zip(roles,(slice(None,len(fit)),slice(len(fit),None)),strict=True):
                y,p = label[sl],score[sl]
                pr,re,th = precision_recall_curve(y,p)
                results[arm][role] = {**candidate_metrics(y,p,include_roc=True),
                    "exact_pr":[pr.tolist(),re.tolist(),th.tolist()],
                    "positive_quantiles":np.quantile(p[y],[.05,.5,.95]).tolist(),
                    "negative_quantiles":np.quantile(p[~y],[.05,.5,.95]).tolist(),
                    "z_outliers":{str(k):int((np.abs(normalized[sl])>k).sum()) for k in (5,10)}}
            det,hits[arm],_=detection(rows["quality_dev"],scores[arm],cuts,policy)
            results[arm]["detection"] = det
            archived = json.loads(z.read("roi/summary.json"))["arms"][arm]
            if abs(results[arm]["quality_dev"]["ap"]-archived["candidate"]["ap"])>1e-10 or det!=archived["actual_detection"]:
                raise ValueError("Frozen score reproduction differs")
            low = np.array([.05<r["box"][0]<=.10 for r in dev])
            bg = np.array([r["kind"]=="Background" for r in dev])
            results[arm]["low_budget"]=budget(label[len(fit):][low],scores[arm][low],bg[low],.05)
        by_image={}
        for i,r in enumerate(dev):
            by_image.setdefault(r["image"],[]).append(i)
        transitions={}
        for name, group in (("gain",hits["B"]-hits["A"]),("loss",hits["A"]-hits["B"])):
            transitions[name]=[{"image":i,"gt":g,"size":size,"candidates":[
                {"rank":dev[j]["rank"],"box":dev[j]["box"],"iou":dev[j]["iou"],"target":dev[j]["target"],
                 "features":dev[j]["features"],"scores":{a:float(scores[a][j]) for a in "ABC"}}
                for j in by_image[i]]} for i,g,size in sorted(group)]
        with out.open("x",encoding="utf8") as f:
            json.dump({"arms":results,"transitions":transitions},f,allow_nan=False)
        for a,r in results.items():
            print(a,[(k,r[k]["ap"],r[k]["roc_auc"]) for k in roles],r["low_budget"])
        print({k:len(v) for k,v in transitions.items()})


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("zip",type=Path)
    parser.add_argument("output",type=Path)
    args=parser.parse_args()
    diagnose(args.zip,args.output)
