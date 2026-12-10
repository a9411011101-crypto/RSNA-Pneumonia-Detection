"""Private ROI Pilot plots from verified aggregate summary only."""

import argparse
from html import escape
import json
from pathlib import Path

SERIES={"A":"#70859a","B":"#5f8271","C":"#a88873"}


def text(x,y,label,size=14):
    return f'<text x="{x}" y="{y}" font-size="{size}">{escape(label)}</text>'


def render(summary, output):
    if summary["run_id"]!="e6-roi-quality-pilot-v1" or set(summary["arms"])!={"A","B","C"}:
        raise ValueError("Plot source must be an ROI Pilot summary")
    blocks=[]
    blocks.append(text(24,36,"E6｜ROI Train-only Pilot",22))
    blocks.append(text(24,63,"左：Candidate PR｜右：相同背景 FP 預算的低信心真命中"))
    blocks.append('<path d="M70 100 V320 H425 M500 100 V320 H850" fill="none" stroke="#596979"/>')
    for i,(arm,report) in enumerate(summary["arms"].items()):
        m=report["candidate"]
        path=" ".join(f"{70+355*x:.1f},{320-220*y:.1f}" for x,y in
                      zip(m["pr_curve_recall_grid"],m["pr_curve_precision_envelope"],strict=True))
        color=SERIES[arm]
        blocks.append(f'<polyline points="{path}" fill="none" stroke="{color}" stroke-width="2"/>')
        for j,key in enumerate(("0.05","0.1")):
            r=report["low_confidence_budget"].get(key)
            if r:
                h=220*r["recall"]
                blocks.append(f'<rect x="{565+j*145+i*24}" y="{320-h:.1f}" width="20" height="{h:.1f}" fill="{color}"/>')
        blocks.append(f'<circle cx="{75+i*115}" cy="379" r="5" fill="{color}"/>')
        blocks.append(text(85+i*115,384,f'{arm} AP {m["ap"]:.3f}',12))
    blocks+= [text(6,105,"1.0",11),text(6,323,"0",11),text(70,342,"0",11),
              text(370,342,"Recall 1.0",11),text(556,343,"5% 背景預算",11),
              text(704,343,"10% 背景預算",11),text(470,105,"100%",11),
              text(478,323,"0%",11),text(475,384,summary["decision"],13)]
    output.mkdir(parents=True,exist_ok=True)
    (output/"roi-pilot-diagnostics.svg").write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 880 410" role="img">'
        '<title>ROI Train-only Pilot</title><rect width="880" height="410" fill="#fbfaf7"/>'
        '<g fill="#26353f" font-family="Noto Sans TC, Microsoft JhengHei, sans-serif">'
        +"".join(blocks)+"</g></svg>\n",encoding="utf8")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("summary",type=Path)
    parser.add_argument("output",type=Path)
    args=parser.parse_args()
    render(json.loads(args.summary.read_bytes()),args.output)
