"""Plot public aggregates without loading or rescoring the private Holdout."""

import json
from pathlib import Path

from results.external.update_milestones import svg,text

ROOT=Path(__file__).parent


def main():
    d=json.loads((ROOT/"e1-transfer-holdout-summary.json").read_bytes())
    c=d["calibration_reference"]["delta_vs_a"]
    h=d["delta_vs_a"]
    lo,hi=d["bootstrap"]["ci95"]
    origin,span=255,480
    x=lambda v: origin+v*span/.01
    body=[f'<path d="M{origin} 66 V219" stroke="#7e8592" stroke-dasharray="4 4"/>']
    for value in (-.004,0,.004,.008):
        body.append(text(x(value)-15,231,f"{value:+.3f}",11))
    for j,(label,delta) in enumerate((("Calibration",c["ap"]),("Holdout",h["ap"]))):
        y=115+j*67
        body.append(text(48,y,label))
        if j:
            body.append(f'<path d="M{x(lo):.2f} {y-5} H{x(hi):.2f}" stroke="#8194a9" stroke-width="5"/>')
        body.append(f'<circle cx="{x(delta):.2f}" cy="{y-5}" r="5" fill="#597d6b"/>')
        body.append(text(664,y,f"{delta:+.6f}"))
    svg(ROOT/"e1-transfer-holdout-ci.svg","Transfer minus A | Calibration and frozen Holdout",
        "Holdout: 20,000 patient-ID stratified draws, seed 42. 95% interval crosses zero.",780,267,body)
    body=[]
    for x0,label,delta in ((25,"Calibration",c),(395,"Holdout",h)):
        body.append(text(x0,76,label,17))
        fields=(("Overall Recall (pp)",100*delta["recall"]),("Background FP",delta["background_fp"]),
                ("Duplicate FP",delta["duplicate_fp"]),("Localization FP",delta["localization_fp"]))
        for i,(name,value) in enumerate(fields):
            y=114+i*32
            body.extend((text(x0,y,name),text(x0+222,y,f"{value:+.3f}" if i==0 else f"{value:+d}")))
    svg(ROOT/"e1-transfer-holdout-tradeoff.svg","Transfer minus A | Recall and false positives",
        "Different units are labeled. Positive FP changes mean more false positives.",780,256,body)
    body=[text(31,69,"GT size"),text(225,69,"Frozen A"),text(430,69,"Transfer 0.05"),text(652,69,"Delta (pp)")]
    for i,name in enumerate(("Small","Medium","Large")):
        a=d["arms"]["A"]["by_size"][name]
        t=d["arms"]["transfer"]["by_size"][name]
        y=114+i*41
        body.extend((text(31,y,name),text(225,y,f'{a["tp"]}/{a["gt"]} · {a["recall"]:.2%}'),
                     text(430,y,f'{t["tp"]}/{t["gt"]} · {t["recall"]:.2%}'),
                     text(652,y,f'{100*(t["recall"]-a["recall"]):+.3f}')))
    svg(ROOT/"e1-transfer-holdout-size.svg","Frozen Holdout | Recall by GT size",
        "Matched GT / eligible GT using the existing size cutoffs and one-to-one diagnostics.",780,242,body)


if __name__=="__main__":
    main()
