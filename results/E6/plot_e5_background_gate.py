"""Render the public E5 selective background-gate comparison."""
from pathlib import Path
import json

HERE=Path(__file__).parent

def render(source=HERE/"e5-background-gate-calibration.json", target=HERE/"e5-background-gate-calibration.svg"):
    d=json.loads(source.read_text(encoding="utf-8")); arms=d["arms"]; colors={"TTA":"#7C8C8A","E5_gate":"#A9847A","confidence_control":"#9B927B"}; labels={"TTA":"固定 TTA","E5_gate":"E5-B 選擇性抑制","confidence_control":"等介入數信心對照"}
    body=['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 920 430" role="img"><title>E6 E5-B 選擇性背景抑制</title><rect width="920" height="430" fill="#f4f1ec"/>','<g fill="#293c45" font-family="Noto Sans TC, Microsoft JhengHei, sans-serif">','<text x="30" y="35" font-size="24" font-weight="bold">E6 Calibration｜選擇性背景抑制</text>','<text x="30" y="62" font-size="13">固定 p=0.25；2,668 張、957 GT；RSNA-style AP</text>']
    for j,(metric,title,scale) in enumerate((("ap","AP",500),("new_zero_background_images","新增零分背景影像",.8),("background_fp_boxes","背景 FP 框",.45))):
        x=30+j*300; body.append(f'<text x="{x}" y="105" font-size="16" font-weight="bold">{title}</text>')
        for i,name in enumerate(colors):
            y=135+i*52; value=arms[name][metric]; width=value*scale; shown=f"{value:.6f}" if metric=="ap" else str(value)
            body.extend((f'<text x="{x}" y="{y+17}" font-size="12">{labels[name]}</text>',f'<rect x="{x+135}" y="{y}" width="{width:.2f}" height="24" fill="{colors[name]}" rx="2"/>',f'<text x="{x+142+width:.2f}" y="{y+17}" font-size="12">{shown}</text>'))
    body.extend(('<line x1="30" y1="315" x2="870" y2="315" stroke="#C8C1B7"/>','<text x="30" y="345" font-size="15" font-weight="bold">判定：FAIL｜ΔAP +0.000587 &lt; +0.005；Recall 與 Small Recall 護欄通過</text>','<text x="30" y="372" font-size="13">E5-B：保留 TTA 新增命中 71/74（95.95%）；高 IoU 命中 377→375；新增零分背景 408→396</text>','<text x="30" y="398" font-size="13">20,000 次配對 Bootstrap：ΔAP 95% CI [−0.001634, +0.002543]</text>','</g></svg>'))
    target.write_text('\n'.join(body)+'\n',encoding='utf-8')

if __name__=="__main__": render()
