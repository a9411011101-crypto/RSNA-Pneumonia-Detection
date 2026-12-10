"""Draw diagnostic Oracle AP changes from verified public aggregates."""
import json
from pathlib import Path

HERE=Path(__file__).parent


def render(data):
    svg=['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 760 335" role="img">',
         '<title>新增背景影像的 AP 代價</title><rect width="760" height="335" fill="#f4f1ec"/>',
         '<g fill="#293c45" font-family="Noto Sans TC, Microsoft JhengHei, sans-serif">',
         '<text x="24" y="34" font-size="23">新增背景影像的 AP 代價</text>',
         '<text x="24" y="62" font-size="14">固定候選 · Oracle ΔAP · 各效果分開計算</text>']
    for col,(split,title,n) in enumerate((("calibration","Calibration",2668),("held_out","Holdout",2669))):
        x=24+col*370
        m=data["partitions"][split]["methods"]
        svg.append(f'<text x="{x}" y="100" font-size="16">{title} · {n:,} 張</text>')
        values=[("P1 移除新入分母的背景片",m["P1_vs_B"]["new_background_oracle_delta"],"#8b99a6"),
                ("TTA 移除新入分母的背景片",m["TTA_vs_A"]["new_background_oracle_delta"],"#78908a"),
                ("TTA 矯正已命中框的位置",m["TTA"]["localization_oracle_delta"],"#ae8575")]
        for i,(label,value,color) in enumerate(values):
            y=132+i*63
            svg.extend((f'<text x="{x}" y="{y}" font-size="14">{label}</text>',
                        f'<rect x="{x}" y="{y+9}" width="{value*5300:.2f}" height="13" fill="{color}" rx="2"/>',
                        f'<text x="{x+285}" y="{y+21}" font-size="13">+{value:.6f}</text>'))
    svg.append('<text x="24" y="320" font-size="13">GT 僅用於診斷。個別增益不可相加，亦不代表部署收益。</text>')
    return '\n'.join(svg+['</g></svg>',''])


if __name__=="__main__":
    d=json.loads((HERE/"background-ap-diagnostic.json").read_bytes())
    (HERE/"background-ap-diagnostic.svg").write_text(render(d),encoding="utf-8")
