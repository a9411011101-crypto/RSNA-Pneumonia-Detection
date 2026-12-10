"""Generate the final TTA AP and background FP comparison from CPU receipts."""
import json
from pathlib import Path

HERE = Path(__file__).parent


def render(data):
    text = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 760 325" role="img">',
            '<title>正式 E1 TTA 評分比較</title><rect width="760" height="325" fill="#f4f1ec"/>',
            '<g fill="#293c45" font-family="Noto Sans TC, Microsoft JhengHei, sans-serif">',
            '<text x="22" y="35" font-size="24">正式 E1 TTA｜AP 與背景誤報</text>',
            '<text x="22" y="62" font-size="15">固定 A／T1／T2 · Calibration 2,668 張 · Holdout 2,669 張</text>',
            '<text x="155" y="100" font-size="16">RSNA-style AP</text><text x="465" y="100" font-size="16">背景 FP</text>']
    for split, title in (("calibration","Calibration"),("held_out","Holdout")):
        for index,(name,color) in enumerate(zip(("A","T1","T2"),("#78908a","#8694a6","#ae8575"))):
            y = 124+index*28+(110 if split=="held_out" else 0)
            row=data["validation"][split]["metrics"][name]
            ap,bg=row["ap"],row["fp_types"]["Background"]
            text.extend((f'<text x="22" y="{y+12}" font-size="14">{title} {name}</text>',
                         f'<rect x="155" y="{y}" width="{ap*900:.2f}" height="15" fill="{color}"/>',
                         f'<text x="360" y="{y+12}" font-size="14">{ap:.6f}</text>',
                         f'<rect x="465" y="{y}" width="{bg*.31:.2f}" height="15" fill="{color}"/>',
                         f'<text x="701" y="{y+12}" font-size="14">{bg}</text>'))
    return '\n'.join(text+['</g></svg>',''])


if __name__=="__main__":
    source=json.loads((HERE/"tta-external-results.json").read_bytes())
    (HERE/"tta-external-tradeoff.svg").write_text(render(source),encoding="utf-8")
