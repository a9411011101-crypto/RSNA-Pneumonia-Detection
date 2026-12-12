"""Private ROI Pilot plots from verified aggregate summary only."""

import argparse
from datetime import datetime, timezone
from hashlib import sha256
from html import escape
import json
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from src.analysis import verified_receipt
from src.progress import stage, work_progress

SERIES={"A":"#70859a","B":"#5f8271","C":"#a88873"}
NAMES={"A":"A｜十項特徵","B":"B｜十項＋ROI","C":"C｜ROI-only"}


def text(x,y,label,size=14):
    return f'<text x="{x}" y="{y}" font-size="{size}">{escape(label)}</text>'


def write_svg(output, name, title, width, height, blocks):
    path=output/name
    path.write_text(
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" role="img">'
        f'<title>{escape(title)}</title><rect width="{width}" height="{height}" fill="#fbfaf7"/>'
        '<g fill="#26353f" font-family="Noto Sans TC, Microsoft JhengHei, sans-serif">'
        +"".join(blocks)+"</g></svg>\n",encoding="utf8")
    return path


def line(x0,y0,x1,y1,color="#697782",width=1):
    return f'<path d="M{x0} {y0} L{x1} {y1}" stroke="{color}" stroke-width="{width}" fill="none"/>'


def curve(xs, ys, x0, y0, color, width=205, height=160):
    points=" ".join(f"{x0+width*x:.2f},{y0-height*y:.2f}" for x,y in zip(xs,ys,strict=True))
    return f'<polyline points="{points}" fill="none" stroke="{color}" stroke-width="2"/>'


def render(summary, output):
    if summary["run_id"]!="e6-roi-quality-pilot-v1" or set(summary["arms"])!={"A","B","C"}:
        raise ValueError("Plot source must be an ROI Pilot summary")
    output.mkdir(parents=True,exist_ok=True)
    reports=summary["arms"]
    scope=f'Train-only quality-dev · {summary.get("dev_images","未登錄")} 張影像 · {summary["dev"]:,} 個候選 · 主要比較 B 對 A'
    legend=[text(28+i*208,84,NAMES[arm]) for i,arm in enumerate(SERIES)]
    legend += [line(180+i*208,79,202+i*208,79,color,5) for i,color in enumerate(SERIES.values())]
    title="E6｜ROI 候選品質與低信心救援"
    blocks=[text(28,35,title,22),text(28,61,scope),*legend]
    have_roc=all("roc_fpr" in r["candidate"] for r in reports.values())
    for x,title_x,axis in ((55,"Candidate PR｜Precision","Recall"),
                          (325,"Candidate ROC｜True-positive rate" if have_roc else "Candidate ROC-AUC",
                           "False-positive rate" if have_roc else "原摘要未保存 ROC 曲線"),
                          (595,"低信心命中率｜背景 FP 預算","")):
        blocks.extend([text(x,122,title_x),line(x,145,x,305),line(x,305,x+205,305),
                       text(x-22,151,"1.0",11),text(x-17,307,"0",11),
                       text(x,346 if x==325 and not have_roc else 332,axis,12)])
    if have_roc:
        blocks.append(line(325,305,530,145,"#b4b8ba"))
    for i,arm in enumerate(SERIES):
        report=reports[arm]
        m=report["candidate"]
        color=SERIES[arm]
        blocks.append(curve(m["pr_curve_recall_grid"],m["pr_curve_precision_envelope"],55,305,color))
        if have_roc:
            blocks.append(curve(m["roc_fpr"],m["roc_tpr"],325,305,color))
        else:
            x=363+i*61
            h=160*m["roc_auc"]
            blocks.append(f'<rect x="{x}" y="{305-h:.1f}" width="25" height="{h:.1f}" fill="{color}"/>')
            blocks.append(text(x,299-h,f'{m["roc_auc"]:.3f}',10))
            blocks.append(text(x+8,320,arm,11))
        for j,key in enumerate(("0.05","0.1")):
            r=report["low_confidence_budget"].get(key)
            x=615+j*98+i*22
            if r is None:
                blocks.append(text(x,297,"N/A",9))
            else:
                h=160*r["recall"]
                blocks.append(f'<rect x="{x}" y="{305-h:.1f}" width="18" height="{h:.1f}" fill="{color}"/>')
                blocks.append(text(x,299-h,f'{100*r["recall"]:.0f}%',9))
        blocks.append(text(28+i*265,365,f'{arm}｜AP {m["ap"]:.4f} · AUC {m["roc_auc"]:.4f}',13))
    blocks += [text(634,332,"5%",11),text(732,332,"10%",11),
               text(28,390,f'低信心子群｜{summary["low_positive"]:,} 個正例 · {summary["low_background"]:,} 個背景候選',13)]
    paths=[write_svg(output,"roi-pilot-diagnostics.svg",title,840,410,blocks)]

    title="E6｜固定偵測操作點比較"
    blocks=[text(28,35,title,22),text(28,61,scope),*legend]
    iou_keys=tuple(sorted(reports["A"]["actual_detection"]["iou_ap"],key=float))
    groups=[
        ("偵測指標", ("AP","Precision","Recall","F1"),
         lambda r: [r[k] for k in ("ap","precision","recall","f1")], True),
        ("依 GT 尺寸的 Recall", ("Small","Medium","Large"),
         lambda r: [r["size"][s]["recall"] for s in ("Small","Medium","Large")], True),
        ("FP 類別（框數）", ("Background","Duplicate","Localization"),
         lambda r: [r["fp_types"][s] for s in ("Background","Duplicate","Localization")], False),
        ("八個 IoU 的影像平均分數", iou_keys,
         lambda r: [r["iou_ap"][k] for k in iou_keys], True),
    ]
    digits=(".3f",".3f","d",".2f")
    for row,(heading,labels,values,is_rate) in enumerate(groups):
        start_y=115+row*132
        measured={a:values(r["actual_detection"]) for a,r in reports.items()}
        upper=1 if is_rate else max(1,max(max(v) for v in measured.values()))
        blocks.extend([text(28,start_y,heading),text(652,start_y,f'共同縱軸：0–{upper}',12)])
        step=760/len(labels)
        for col,label in enumerate(labels):
            x=43+col*step
            base=start_y+90
            pitch=24 if row==3 else 31
            blocks.append(line(x,base,x+min(2*pitch+24,step-12),base))
            for i,arm in enumerate(SERIES):
                value=measured[arm][col]
                h=51*value/upper
                blocks.append(f'<rect x="{x+i*pitch}" y="{base-h:.2f}" width="20" height="{h:.2f}" fill="{SERIES[arm]}"/>')
                blocks.append(text(x+i*pitch,base-h-6,format(value,digits[row]),9))
            blocks.append(text(x,base+18,str(label),11))
    paths.append(write_svg(output,"roi-pilot-detection.svg",title,840,650,blocks))

    title="E6｜配對區間與實際命中轉移"
    measures=(("candidate_ap","Candidate AP",summary["candidate_ap_delta"]),
              ("high_iou_ap","高 IoU Candidate AP",summary["high_iou_ap_delta"]),
              ("low_confidence_budget_recall","低信心真命中保留率（5% 背景預算）",None))
    a,b=(reports[k]["low_confidence_budget"].get("0.05") for k in "AB")
    measures=(*measures[:2],(measures[2][0],measures[2][1],b["recall"]-a["recall"] if a and b else None))
    extent=max([.01,*(abs(v) for k,_,d in measures for v in
                     (*summary["bootstrap"].get(k,{}).get("ci95",[]),) + (() if d is None else (d,)))])
    xcoord=lambda v: 565+220*v/extent
    blocks=[text(28,35,title,22),text(28,61,scope),text(28,86,"B − A｜分層配對 bootstrap 95% CI（未校正）"),
            line(565,106,565,223),text(345,244,f'−{extent:.3f}',11),text(559,244,"0",11),
            text(752,244,f'+{extent:.3f}',11)]
    for i,(key,label,delta) in enumerate(measures):
        y=124+42*i
        interval=summary["bootstrap"].get(key)
        blocks.append(text(28,y,label))
        if interval is not None and delta is not None:
            lo,hi=interval["ci95"]
            blocks.append(line(xcoord(lo),y-4,xcoord(hi),y-4,SERIES["B"],3))
            blocks.append(f'<circle cx="{xcoord(delta)}" cy="{y-4}" r="4" fill="{SERIES["B"]}"/>')
            blocks.append(text(28,y+17,f'{delta:+.4f} [{lo:+.4f}, {hi:+.4f}] · 有效抽樣 {interval["valid_draws"]:,}',11))
        else:
            blocks.append(text(28,y+17,"N/A｜子群或有效抽樣不足",11))
    for i,arm in enumerate(("B","C")):
        change=summary["changes_vs_A"][arm]
        by_size="　".join(f'{size} +{change["gained_by_size"][size]}/−{change["lost_by_size"][size]}'
                         for size in ("Small","Medium","Large"))
        blocks.append(text(28,282+27*i,f'{arm} 對 A｜GT 新增 {change["gt_gained"]}／失去 {change["gt_lost"]}　{by_size}',13))
    blocks.append(text(28,339,f'Pilot 判定｜{summary["decision"]}',13))
    paths.append(write_svg(output,"roi-pilot-intervals.svg",title,840,360,blocks))
    return paths


def export_run(run, destination):
    filenames=("summary.json","lr-A.json","lr-B.json","lr-C.json")
    identity={"run_sha256":sha256((run/"run-manifest.json").read_bytes()).hexdigest(),
              "features_sha256":sha256((run/"features/manifest.json").read_bytes()).hexdigest()}
    with stage("Verify ROI result receipt and render figures"):
        if not verified_receipt(run,"result-manifest.json",identity,filenames):
            raise ValueError("Committed ROI result failed verification")
        paths=render(json.loads((run/"summary.json").read_bytes()),run/"plots")
    members=[run/name for name in (*filenames,"run-manifest.json","result-manifest.json",
                                  "features/manifest.json","smoke/batch-00000.json")]
    members+=sorted((run/"logs").glob("*.log"))+sorted((run/"features").glob("batch-*.json"))+paths
    digests={}
    with stage("Package private ROI receipts"), ZipFile(destination,"x",ZIP_DEFLATED) as archive:
        with work_progress("Package ROI receipts",len(members),unit="file") as tick:
            for path in members:
                name=path.relative_to(run).as_posix()
                data=path.read_bytes()
                digests[name]=sha256(data).hexdigest()
                archive.writestr(name,data)
                tick()
        archive.writestr("export-manifest.json",json.dumps(digests,indent=2))
    with stage("Verify private ROI ZIP"), ZipFile(destination) as archive:
        with work_progress("Verify packaged receipts",len(digests),unit="file") as tick:
            for name,digest in digests.items():
                if sha256(archive.read(name)).hexdigest()!=digest:
                    raise ValueError(f"Packaged member SHA-256 mismatch: {name}")
                tick()
        json.loads(archive.read("export-manifest.json"))
    print(destination,sha256(destination.read_bytes()).hexdigest(),flush=True)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source",type=Path)
    parser.add_argument("output",type=Path)
    parser.add_argument("--export-run",action="store_true")
    args=parser.parse_args()
    if args.export_run:
        export_run(args.source,args.output)
    else:
        render(json.loads(args.source.read_bytes()),args.output)
