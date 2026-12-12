"""Regenerate current public comparison artifacts from archived aggregate evidence."""

import csv
import json
from html import escape
from pathlib import Path
from statistics import correlation

from results.E7.decision_review import frontier

ROOT = Path(__file__).parent
E7 = ROOT.parent / "E7"
R2 = E7 / "round2"


def load(path):
    return json.loads(path.read_bytes())


def average_ranks(values):
    ordered = sorted(values)
    return [(ordered.index(v) + len(ordered) - ordered[::-1].index(v) + 1) / 2 for v in values]


def association(rows, key):
    x = [r["holdout"] for r in rows]
    y = [r[key] for r in rows]
    base = next(r for r in rows if r["method"] == "E1")
    comparable = [r for r in rows if r[key] != base[key] and r["holdout"] != base["holdout"]]
    return {"n": len(rows), "pearson": correlation(x,y),
            "spearman": correlation(average_ranks(x),average_ranks(y)),
            "direction_vs_E1": {"agree":sum((r[key]>base[key]) == (r["holdout"]>base["holdout"])
                                          for r in comparable), "non_tied":len(comparable)}}


def text(x,y,value,size=14):
    return f'<text x="{x}" y="{y}" font-size="{size}">{escape(str(value))}</text>'


def svg(path,title,note,width,height,body):
    path.write_text(
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" role="img">'
        f'<title>{escape(title)}</title><rect width="100%" height="100%" rx="12" fill="#fbfaf7"/>'
        f'<g font-family="Arial,sans-serif" fill="#253246">{text(20,34,title,22)}'
        + "".join(body) + text(20,height-14,note,12) + '</g></svg>\n', encoding="utf8")


def panels(filename,title,note,groups,columns=2):
    width = 800
    cell = width/columns
    row_height = 46 + 24*max(len(values) for _,values,_ in groups)
    height = 76 + row_height*((len(groups)+columns-1)//columns)
    body = []
    for i,(label,values,fmt) in enumerate(groups):
        x = 20 + i%columns*cell
        y = 66 + i//columns*row_height
        body.append(text(x,y,label,16))
        max_value = max(abs(v) for _,v in values) or 1
        signed = any(v < 0 for _,v in values)
        span = cell - 221
        if signed:
            axis = x + 116 + span/2
            body.append(f'<path d="M{axis:.2f} {y+6} V{y+24*len(values)+6}" stroke="#87909c"/>')
        for j,(name,value) in enumerate(values,1):
            baseline = axis if signed else x+116
            magnitude = abs(value)/max_value*span/(2 if signed else 1)
            if value < 0:
                baseline -= magnitude
            ypos = y+24*j
            color = "#597d6b" if name in ("A","B","E7-A","E7-B") else "#768ba3"
            body.extend((text(x,ypos,name,12),
                         f'<rect x="{baseline}" y="{ypos-11}" width="{magnitude:.3f}" height="11" rx="2" fill="{color}"/>',
                         text(x+cell-96,ypos,format(value,fmt),12)))
    svg(ROOT/filename,title,note,width,height,body)


def main():
    with (ROOT/"external_evaluation_summary.csv").open(encoding="utf8",newline="") as f:
        rows = [{"method":r["experiment"],"holdout":float(r["common_holdout_ap"]) if r["common_holdout_ap"] else None,
                 "public":float(r["public_score"]),"private":float(r["private_score"]),
                 "evidence":"researcher report" if r["experiment"] in ("E0-Historical","E1") else "Kaggle screenshot"}
                for r in csv.DictReader(f) if r["status"] != "ALIASED_IDENTICAL"]
    r1 = load(E7/"round1/external-acceptance.json")["kaggle"]
    r1_ap = load(E7/"round1/confirmation.json")["holdout"]["selected"]["ap"]
    rows.append({"method":"E7-R1","holdout":r1_ap,"public":r1["public_score"],
                 "private":r1["private_score"],"evidence":"Kaggle screenshot"})
    result = load(R2/"soft_nms_dual_summary.json")
    external = load(R2/"soft_nms_external_receipt.json")
    for k,item in external["scores"].items():
        rows.append({"method":"E7-"+k,"holdout":result["arms"][k]["ap"],
                     "public":item["public_score"],"private":item["private_score"],"evidence":item["score_evidence"]})
    learned = load(R2/"e1-transfer-kaggle-receipt.json")
    transfer = load(R2/"e1-transfer-holdout-summary.json")
    rows.append({"method":"E7-LQ","holdout":transfer["arms"]["transfer"]["ap"],
                 "public":learned["public_score"],"private":learned["private_score"],
                 "evidence":learned["score_evidence"]})
    e6 = ROOT.parent / "E6"
    p1 = load(e6/"p1-external-score.json")
    tta = load(e6/"tta-external-score.json")
    for name,receipt,ap in (
        ("E6-P1",p1,load(e6/"p1-external-holdout.json")["metrics"]["P1"]["ap"]),
        ("E6-TTA",tta,load(e6/"tta-external-results.json")["validation"]["held_out"]["metrics"]["T2"]["ap"]),
    ):
        rows.append({"method":name,"holdout":ap,"public":receipt["public"],
                     "private":receipt["private"],"evidence":receipt["score_evidence"]})
    base = next(r for r in rows if r["method"] == "E1")
    for r in rows:
        r.update({f"delta_{k}_vs_e1":r[k]-base[k] if r[k] is not None else None
                  for k in ("holdout","public","private")})
    with (ROOT/"current_scores.csv").open("w",encoding="utf8",newline="") as f:
        writer=csv.DictWriter(f,fieldnames=rows[0]); writer.writeheader(); writer.writerows(rows)
    common = [r for r in rows if r["holdout"] is not None]
    stats={}
    for k in ("public","private"):
        stats[k] = association(common,k)
        without = [r for r in common if r["method"]!="E1"]
        stats[k]["without_E1"] = {
            "pearson":correlation([r["holdout"] for r in without],[r[k] for r in without]),
            "spearman":correlation(average_ranks([r["holdout"] for r in without]),average_ranks([r[k] for r in without]))}
    armdata = {**result["arms"],"LQ":transfer["arms"]["transfer"]}
    metrics=("ap","precision","recall","small_recall","f1","background_fp","duplicate_fp")
    variants=[{**item,"small_recall":item["by_size"]["Small"]["recall"]} for item in armdata.values()]
    summary={"associations":stats,"holdout_pareto":[name for name,keep in zip(armdata,frontier(variants,metrics)) if keep],
             "public_top":max(rows,key=lambda r:r["public"])["method"],
             "private_top":max(rows,key=lambda r:r["private"])["method"],
             "source":"Archived Stage 2 scores, E7 and E6 external receipts and fixed Holdout aggregates"}
    (ROOT/"current_analysis.json").write_text(json.dumps(summary,indent=2)+"\n",encoding="utf8")
    panels("current_performance.svg",f"Research performance | {len(rows)} methods",
           "Separate protocols. E0 Historical and E1 Kaggle scores are researcher-reported. Aliases omitted.",
           [(label,[(r["method"],r[key]) for r in rows if r[key] is not None],fmt)
            for label,key,fmt in (("Common Holdout AP","holdout",".6f"),("Kaggle Private","private",".5f"),
                                  ("Kaggle Public","public",".5f"),("Private change vs E1","delta_private_vs_e1","+.5f"),
                                  ("Public change vs E1","delta_public_vs_e1","+.5f"))])
    order=("E0-Historical","E1","E4-H","E7-R1","E7-B","E6-P1","E6-TTA")
    panels("private_progression.svg","Selected Private best milestones",
           "Selected record improvements, not every experiment. E0 Historical and E1 researcher-reported.",
           [("Private Score",[(name,next(r["private"] for r in rows if r["method"]==name)) for name in order],".5f")],1)
    by_name = {r["method"]:r for r in rows}
    panels("research_targets.svg","Plan B | targets by metric and method",
           "Independent metric targets. Balanced and exploratory results refer to distinct frozen policies.",
           [("Common Holdout AP", [("E1",base["holdout"]),("Balanced A",by_name["E7-A"]["holdout"]),
              ("Exploratory B",by_name["E7-B"]["holdout"]),("Basic",.197),("Ideal",.210)],".6f"),
            ("Private score",[("E1",base["private"]),("E6-TTA",by_name["E6-TTA"]["private"]),("Ideal",.150)],".5f"),
            ("Public score",[("E1",base["public"]),("E5-F2",by_name["E5-F2"]["public"]),("Ideal",.100)],".5f"),
            ("Small Recall (%)",[(n,100*result["arms"][n]["by_size"]["Small"]["recall"]) for n in ("E1","A","B")]
                +[("Basic",29.66),("Ideal",35)],".2f"),
            ("Background FP reduction vs E1 (%)",[(n,100*(1-result["arms"][n]["background_fp"]/result["arms"]["E1"]["background_fp"]))
                for n in ("A","B")]+[("Basic",10),("Ideal",20)],".2f")])
    ci_body=[]
    origin=195
    scale=480/.03
    ci_body.append(f'<path d="M{origin} 64 V166" stroke="#687484" stroke-dasharray="4 4"/>')
    for value in (0,.01,.02,.03):
        x = origin + value*scale
        ci_body.append(text(x-12,169,f"{value:.2f}",11))
    for i,(name,v) in enumerate(result["bootstrap"]["contrasts_vs_R1"].items()):
        y=93+53*i
        ci_body.append(text(22,y,f"{name} vs E7-R1",14))
        for key,color,w in (("ci97_5_bonferroni","#b08468",2),("ci95","#597d6b",6)):
            low,high=v[key]
            ci_body.append(f'<path d="M{origin+low*scale:.2f} {y-5} H{origin+high*scale:.2f}" stroke="{color}" stroke-width="{w}"/>')
        ci_body.append(f'<circle cx="{origin+v["delta_ap"]*scale:.2f}" cy="{y-5}" r="5" fill="#253246"/>')
        ci_body.append(text(695,y,f'{v["delta_ap"]:+.6f}',13))
    svg(ROOT/"soft_nms_intervals.svg","Common Holdout | paired differences in AP",
        "Thin: Bonferroni 97.5% each; thick: 95%. 20,000 stratified patient draws, seed 42.",800,199,ci_body)
    focus= [(label,[(n,100*v[key] if pct else v[key]) for n,v in armdata.items()],fmt)
            for label,key,pct,fmt in (("Holdout AP","ap",False,".6f"),("Precision (%)","precision",True,".2f"),
                ("Recall (%)","recall",True,".2f"),("Background FP","background_fp",False,"d"),
                ("Duplicate FP","duplicate_fp",False,"d"),("F1","f1",False,".4f"))]
    focus.append(("Small Recall (%)",[(n,100*v["by_size"]["Small"]["recall"]) for n,v in armdata.items()],".2f"))
    for key in ("public","private"):
        focus.append((f"Kaggle {key}",[(r["method"],r[key]) for r in rows if r["method"] in ("E1","E7-R1","E7-A","E7-B","E7-LQ")],".5f"))
    panels("soft_nms_tradeoff.svg","Frozen E7 policies | AP and detection trade-offs","Holdout n=2,669. Kaggle scores use a separate Test set.",focus,2)
    calibration = load(R2/"soft_nms_last_summary.json")
    policies = {"R1":calibration["baseline"],"A":calibration["results"][-1],"B":calibration["results"][0]}
    panels("soft_nms_calibration.svg","Fixed Calibration | R1 and final candidates",
           "Calibration n=2,668. B exceeded the historical Recall limit; A passed the original Go.",
           [("RSNA-style AP",[(n,v["ap"]) for n,v in policies.items()],".6f"),
            ("Overall Recall (%)",[(n,100*v["recall"]) for n,v in policies.items()],".2f")])
    d=load(R2/"e1-transfer-export-receipt.json")["distributions"]
    panels("current_test_predictions.svg","Unlabelled Test output | E7 frozen policies",
           "3,000 images. Test ground truth unavailable.",
           [("Output boxes",[(k,v["confidence"]["n"]) for k,v in d.items()],"d"),
            ("Median confidence",[(k,v["confidence"]["median"]) for k,v in d.items()],".6f"),
            ("Images with boxes",[(k,v["nonempty_images"]) for k,v in d.items()],"d"),
            ("Empty images",[(k,v["empty_images"]) for k,v in d.items()],"d")])
    body=[]
    for i,k in enumerate(("public","private")):
        x0=55+i*400
        y0=280
        xval=[r["holdout"] for r in common]; yval=[r[k] for r in common]
        def scale(v, values, width):
            return width*(v-min(values))/(max(values)-min(values))
        body.extend([text(x0,62,f'{k.title()}  r={stats[k]["pearson"]:.3f}  rho={stats[k]["spearman"]:.3f}',16),
                     f'<path d="M{x0} 82 V{y0} H{x0+285}" fill="none" stroke="#657483"/>',
                     text(x0,302,f'{min(xval):.3f}',11),text(x0+112,302,"Holdout AP",11),
                     text(x0+253,302,f'{max(xval):.3f}',11),
                     text(x0-44,89,f'{max(yval):.5f}',11),text(x0-44,280,f'{min(yval):.5f}',11)])
        for r in common:
            x=x0+8+scale(r["holdout"],xval,266)
            y=y0-14-scale(r[k],yval,176)
            color="#597d6b" if r["method"] in ("E7-A","E7-B") else "#768ba3"
            body.append(f'<circle cx="{x:.2f}" cy="{y:.2f}" r="4" fill="{color}"><title>{escape(r["method"])}</title></circle>')
            if r["method"] in ("E7-A","E7-B","E7-R1","E5-F2","E7-LQ"):
                dx,dy = {"E7-R1":(-31,-8),"E7-A":(5,14),"E7-LQ":(-20,16)}.get(r["method"],(-16,-8))
                body.append(text(x+dx,y+dy,r["method"],11))
    svg(ROOT/"current_internal_external.svg",f"Internal vs external | {len(common)} comparable methods",
        "Tied ranks use averages. Descriptive only. Shared data and models; Holdout and Hidden Test repeatedly observed.",800,338,body)


if __name__ == "__main__":
    main()
