"""Generate public E4 aggregates and figures from the verified private ZIP."""
import argparse
import csv
import hashlib
import json
import math
from pathlib import Path
from zipfile import ZipFile

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

plt.rcParams["svg.hashsalt"] = "rsna-e4-formal-v1"

ROOT = Path(__file__).resolve().parents[2]
MODELS = ("E1", "E2", "E4-R", "E4-H")
COLORS = ("#49647c", "#80728f", "#cf8846", "#267768")
COMPARISONS = (("E4-H", "E4-R"), ("E4-R", "E1"), ("E4-H", "E1"))
SPLIT = "RSNA Stage 2 internal Validation | 5,337 images"
sha = lambda data: hashlib.sha256(data).hexdigest()


def checked_summary(archive):
    def require(ok, message):
        if not ok:
            raise ValueError(message)

    with ZipFile(archive) as z:
        require(len(set(z.namelist())) == len(z.namelist()) and z.testzip() is None, "Invalid ZIP")
        read = lambda name: z.read(name + ".json")
        get = lambda name: json.loads(read(name))
        manifest = get("evaluation/manifest")
        protocol = get("evaluation/protocol")
        mining = get("mining/mining_manifest")
        raw = read("evaluation/summary")
        summary = json.loads(raw)
        record = manifest["files"]["summary.json"]
        require(manifest["settings"] == protocol and (record["bytes"], record["sha256"]) ==
                (len(raw), sha(raw)), "Summary or protocol differs from receipt")
        cfg = (ROOT / "configs/E4.json").read_bytes().replace(b"\r\n", b"\n")
        config = json.loads(cfg)
        require(protocol["protocol"] == config["evaluation"], "Evaluation protocol differs")
        arms = [get(f"training/{arm}/protocol") for arm in MODELS[2:]]
        require({k: v for k, v in arms[0].items() if k != "arm"} ==
                {k: v for k, v in arms[1].items() if k != "arm"}, "Arm protocols differ")
        for arm, spec in zip(MODELS[2:], arms, strict=True):
            require((spec["arm"], spec["run_id"], spec["formal"], spec["budget"], spec["config_sha256"]) ==
                    (arm, "formal-e4-v1", True, config["training"], sha(cfg)), "Invalid training protocol")
            require(spec["mining_manifest_sha256"] == sha(read("mining/mining_manifest")), "Mining receipt differs")
            require(all(mining["settings"][k] == v for k, v in spec["source"].items()), "Mining source differs")
        require(mining["settings"]["scope"] == "formal" and mining["settings"]["run_id"] == "hnm-e4-v1"
                and mining["settings"]["inference"] == {"imgsz":512,"conf":.1,"iou":.7,"max_det":300},
                "Invalid mining policy")
        code = {**arms[0]["code"], "src/e4_eval.py":protocol["implementation_sha256"]}
        for name, digest in code.items():
            require(sha((ROOT/name).read_bytes().replace(b"\r\n", b"\n")) == digest, f"Code hash differs: {name}")
        require(mining["settings"]["implementation_sha256"] == code["src/e4.py"], "Mining code differs")
        for name in MODELS[:2]:
            baseline = protocol["baseline"][name]
            report = json.loads((ROOT/f"results/{name}/report-manifest.json").read_bytes())
            native_raw = (ROOT/f"results/{name}/metrics.json").read_bytes()
            native = json.loads(native_raw)
            best = (report.get("checkpoint_sha256") or report["local_audit"]["checkpoint_sha256"])["weights/best.pt"]
            require((baseline["run_id"], baseline["best_sha256"], baseline["splits"], baseline["evaluation_manifest_sha256"]) ==
                    (report["run_id"], best, report["split_hashes"], report["source_receipts_sha256"]["evaluation_manifest.json"]),
                    "Baseline provenance differs")
            require(sha(native_raw)==report["results"]["metrics.json"]["sha256"], "Baseline metric hash differs")
            row = summary["models"][name]
            require((row["yolo_map50"],row["yolo_map50_95"])==(native["mAP50"],native["mAP50_95"]), "Baseline native metrics differ")
            require(arms[0]["source"]["sources"]["splits"]==baseline["splits"], "Training split differs")
            ap = json.loads((ROOT/"results/rsna_ap_validation.json").read_bytes())["results"][name]
            require(ap["source"]==baseline and row["primary_rsna"]==ap["fixed_e3_operating_point"]
                    and row["secondary_rsna"]==ap["saved_candidates"], "Baseline AP or predictions provenance differs")
        require(arms[0]["source"]["weight_sha256"]==protocol["baseline"]["E1"]["best_sha256"] and
                arms[0]["source"]["teacher_run"]==protocol["baseline"]["E1"]["run_id"], "Teacher differs")
        require(set(protocol["checkpoints"])==set(MODELS[2:]) and
                all(len(v)==64 and set(v)<=set("0123456789abcdef") for v in protocol["checkpoints"].values()),
                "Invalid checkpoint digest")
        require((summary["bootstrap_draws"],summary["bootstrap_seed"])==(20000,42)
                and "within-group paired patient resampling" in summary["scope"], "Bootstrap protocol differs")
    return summary, sha(raw)


def aggregate(summary):
    data = {}
    for name in MODELS:
        m = summary["models"][name]
        d, a, s = (m[key] for key in ("diagnostics","primary_rsna","secondary_rsna"))
        t = m["training"]
        if (d["images"],d["background_images"],d["gt_boxes"],d["positive_images"],d["confidence"],d["nms_iou"]) != (5337,4134,1898,1203,.1,.7):
            raise ValueError("Unexpected Validation denominators or settings")
        tp,fp,fn = (d[k] for k in ("tp","fp","fn"))
        for key,value in (("precision",tp/(tp+fp)),("recall",tp/(tp+fn)),("f1",2*tp/(2*tp+fp+fn))):
            if not math.isclose(d[key],value):
                raise ValueError(f"Inconsistent {name} {key}")
        if tp+fn != 1898 or a["submitted_boxes"]!=tp+fp or d["background_fp_images"]!=a["background_images_with_predictions"] or d["positive_no_prediction"]!=a["positive_images_without_predictions"]:
            raise ValueError("Inconsistent diagnostic counts")
        for metric, cutoff in ((a,.1),(s,.001)):
            if (metric["confidence_strictly_above"]!=cutoff or metric["positive_images"]!=1203 or
                    metric["scored_images"]!=1203+metric["background_images_with_predictions"] or
                    metric["scored_images"]+metric["excluded_double_empty_images"]!=5337 or
                    not math.isclose(metric["mean_image_ap"],np.mean(list(metric["mean_image_precision_by_iou"].values())))):
                raise ValueError("Inconsistent RSNA AP or denominator")
        if m["recall_meets_floor"] != (d["recall"]>=.5009717868338558) or (name in MODELS[2:] and t["updates"]!=1280):
            raise ValueError("Recall floor or training budget mismatch")
        data[name] = {"rsna_ap_primary":a["mean_image_ap"],"rsna_ap_secondary":s["mean_image_ap"],
                      **{k:d[k] for k in ("precision","recall","f1","tp","fp","fn","background_fp_per_image",
                                         "positive_no_prediction","positive_unmatched","positive_partial_match","background_fp_images")},
                      "primary_scored_images":a["scored_images"],"secondary_scored_images":s["scored_images"],
                      "yolo_map50":m["yolo_map50"],"yolo_map50_95":m["yolo_map50_95"],
                      "training_seconds":t["training_seconds"],"peak_allocated_gib":t["peak_allocated_bytes"]/2**30,
                      "inference_ms_per_image":m.get("native_speed_ms_per_image",{}).get("inference"),
                      "recall_meets_floor":m["recall_meets_floor"]}
    return data


def render(summary, data, out):
    def save(fig, name, title, subtitle=SPLIT):
        fig.suptitle(title, fontweight="bold")
        fig.text(.5,.018,subtitle,ha="center",fontsize=9)
        fig.tight_layout(rect=(0,.055,1,.93))
        for ext in ("png","svg"):
            metadata = {"Date": None} if ext == "svg" else {}
            fig.savefig(out/"plots"/f"{name}.{ext}",dpi=250,metadata=metadata)
        plt.close(fig)

    def bars(ax,key,label, fmt="%.3f"):
        values=[data[n][key] for n in MODELS]
        marks=ax.bar(MODELS,values,color=COLORS)
        ax.bar_label(marks,fmt=fmt,padding=3,fontsize=9)
        ax.set_ylabel(label)
        ax.set_ylim(0,max(values)*1.24)
        ax.grid(axis="y",alpha=.18)
        ax.set_axisbelow(True)
        ax.spines[["top","right"]].set_visible(False)

    for name,key,title,label in [
        ("rsna_ap","rsna_ap_primary","Primary RSNA-style AP","Mean image AP (confidence > 0.10)"),
        ("background_fp","background_fp_per_image","Background false positives","FP boxes per background image (n=4,134)")]:
        fig,ax=plt.subplots(figsize=(7,4))
        bars(ax,key,label)
        save(fig,name,title)
    for name,title,fields in [
        ("native_vs_rsna","Native YOLO and competition-style metrics",
         [("yolo_map50","YOLO mAP50"),("rsna_ap_primary","RSNA-style AP")]),
        ("precision_recall_f1","Fixed-operation diagnostic trade-off",[(k,k.title()) for k in ("precision","recall","f1")]),
        ("detection_counts","Box-level diagnostic counts",[(k,k.upper()+" boxes") for k in ("tp","fp","fn")])]:
        fig,axes=plt.subplots(1,len(fields),figsize=(4*len(fields),4))
        for ax,(key,label) in zip(axes,fields):
            bars(ax,key,label,"%d" if name=="detection_counts" else "%.3f")
            if name=="precision_recall_f1":
                ax.set_ylim(0,1)
                if key=="recall":ax.axhline(.5009717868338558,color=".35",ls="--",label="Recall floor");ax.legend(fontsize=8)
        save(fig,name,title)
    fig,ax=plt.subplots(figsize=(9,4))
    positions=np.arange(len(COMPARISONS))
    for i,(left,right) in enumerate(COMPARISONS):
        item=summary["paired_bootstrap"][f"{left}_minus_{right}"]
        d=item["delta"];lo,hi=item["ci95"]
        if not math.isclose(d,data[left]["rsna_ap_primary"]-data[right]["rsna_ap_primary"],abs_tol=1e-14) or not lo<=d<=hi:
            raise ValueError("Inconsistent saved bootstrap contrast")
        ax.errorbar(d,i,xerr=[[d-lo],[hi-d]],fmt="o",capsize=5,color=COLORS[MODELS.index(left)])
        ax.text(.99,i,f"{d:+.4f} [{lo:+.4f}, {hi:+.4f}]",transform=ax.get_yaxis_transform(),ha="right",va="bottom",fontsize=9)
    ax.axvline(0,ls="--",color=".4")
    ax.set(xlim=(-.047,.036),ylim=(-.48,2.48),yticks=positions,
           yticklabels=[f"{a} - {b}" for a,b in COMPARISONS],xlabel="Absolute primary AP difference")
    ax.invert_yaxis()
    save(fig,"bootstrap_forest","Saved paired Bootstrap 95% confidence intervals",SPLIT+" | 20,000 draws, seed 42")
    fig,axes=plt.subplots(1,4,figsize=(12,3.5))
    for ax,key,label in zip(axes,("rsna_ap_primary","precision","recall","fp"),("AP (pp)","Precision (pp)","Recall (pp)","FP boxes")):
        delta=(data["E4-H"][key]-data["E4-R"][key])*(1 if key=="fp" else 100)
        ax.bar(["H - R"],[delta],color=COLORS[3])
        ax.axhline(0,color=".5")
        ax.set_title(f"{label}\n{delta:+.0f}" if key=="fp" else f"{label}\n{delta:+.2f}")
    save(fig,"hard_vs_random","E4-H relative to E4-R")
    fig,ax=plt.subplots(figsize=(10,5))
    ax.axis("off")
    nodes=[
        (.5,.87,"Verified E1 best.pt + original training split","#e7edf1"),
        (.25,.65,"E4-R\nRandom negatives each epoch","#f5e5d5"),
        (.75,.65,"E4-H\nE1 mines training negatives; fixed top ranks","#dcece6"),
        (.5,.40,"Matched positive IDs and class positions\n5 epochs × 256 batches, AdamW, batch 32","#e7edf1"),
        (.5,.15,"Fixed epoch 5 checkpoints → shared internal Validation\nconfidence > 0.10, NMS IoU 0.70","#e7edf1")]
    for x,y,label,color in nodes:
        ax.text(x,y,label,transform=ax.transAxes,ha="center",va="center",bbox={"boxstyle":"round,pad=.45","fc":color,"ec":"none"})
    for x in (.25,.75):
        ax.annotate("",xy=(x,.72),xytext=(.5,.82),xycoords="axes fraction",arrowprops={"arrowstyle":"->","color":".45"})
        ax.annotate("",xy=(.5,.48),xytext=(x,.57),xycoords="axes fraction",arrowprops={"arrowstyle":"->","color":".45"})
    ax.annotate("",xy=(.5,.23),xytext=(.5,.32),xycoords="axes fraction",arrowprops={"arrowstyle":"->","color":".45"})
    save(fig,"mining_workflow","E4 sampling strategy and evaluation workflow")


def write_csv(path, rows):
    with path.open("w",encoding="utf8",newline="") as stream:
        writer=csv.DictWriter(stream,fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive",type=Path)
    parser.add_argument("--output",type=Path,default=Path(__file__).parent)
    args=parser.parse_args()
    summary, digest=checked_summary(args.archive)
    data=aggregate(summary)
    out=args.output
    (out/"plots").mkdir(parents=True,exist_ok=True)
    render(summary,data,out)
    write_csv(out/"comparison.csv",[{"model":name,**data[name]} for name in MODELS])
    differences=[]
    for baseline in ("E4-R","E1"):
        for metric,value in data["E4-H"].items():
            ref=data[baseline][metric]
            if type(value) in (float,int) and type(ref) in (float,int):
                delta=value-ref
                differences.append({"comparison":f"E4-H minus {baseline}","metric":metric,
                                    "absolute_delta":delta,"relative_percent":100*delta/ref if ref else None})
    write_csv(out/"differences.csv",differences)
    boot=[]
    for left,right in COMPARISONS:
        item=summary["paired_bootstrap"][f"{left}_minus_{right}"]
        lo,hi=item["ci95"]
        boot.append({"contrast":f"{left} minus {right}","delta":item["delta"],"ci_low":lo,"ci_high":hi,"includes_zero":lo<=0<=hi})
    write_csv(out/"bootstrap.csv",boot)
    products=[*(out/"plots").glob("*.png"),*(out/"plots").glob("*.svg"),
              *(out/n for n in ("comparison.csv","differences.csv","bootstrap.csv"))]
    receipt={"run_id":"formal-e4-v1","mining_run_id":"hnm-e4-v1","source_summary_sha256":digest,
             "source_archive_sha256":sha(args.archive.read_bytes()),
             "plot_script_sha256":sha(Path(__file__).read_bytes().replace(b"\r\n",b"\n")),
             "files":{p.relative_to(out).as_posix():{"sha256":sha(p.read_bytes()),"bytes":p.stat().st_size} for p in sorted(products)}}
    (out/"report-manifest.json").write_text(json.dumps(receipt,indent=2)+"\n",encoding="utf8")


if __name__=="__main__":
    main()
