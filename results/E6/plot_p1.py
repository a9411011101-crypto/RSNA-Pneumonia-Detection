"""Render the P1 paired AP differences from the formal aggregate."""
from html import escape
from pathlib import Path
import json

HERE = Path(__file__).parent


def render():
    data = json.loads((HERE / "p1-calibration.json").read_bytes())
    x = lambda value: 425 + value * 23000
    parts = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 740 240" role="img">',
             '<title>E6 P1 Calibration 配對 AP 差與 95% CI</title>',
             '<rect width="740" height="240" rx="12" fill="#f4f1ec"/>',
             '<g font-family="Noto Sans TC, Microsoft JhengHei, sans-serif" fill="#293c45">',
             '<text x="22" y="33" font-size="23">E6 P1｜Calibration 配對 AP 差</text>',
             '<text x="22" y="61" font-size="15">2,668 張影像 · 分層配對 Bootstrap · 20,000 次 · 95% CI</text>',
             '<path d="M425 80v120" stroke="#8c9a98" stroke-dasharray="5 4"/>']
    labels = ("P1 − B", "P1 − 信心對照", "信心對照 − B")
    for index, ((key, result), label) in enumerate(zip(data["bootstrap"]["intervals"].items(),labels,strict=True)):
        y = 106 + 39 * index
        lo, hi = result["ci95"]
        delta = data["delta_ap"][key]
        parts += [f'<text x="22" y="{y+5}" font-size="16">{escape(label)}</text>',
                  f'<path d="M{x(lo):.2f} {y}H{x(hi):.2f}" stroke="#668782" stroke-width="4"/>',
                  f'<circle cx="{x(delta):.2f}" cy="{y}" r="6" fill="#9a675b"/>',
                  f'<text x="548" y="{y+5}" font-size="14">{delta:+.5f}</text>']
    for v in (-.008,-.004,0,.004):
        parts.append(f'<text x="{x(v):.2f}" y="221" font-size="13" text-anchor="middle">{v:.3f}</text>')
    return '\n'.join(parts + ['</g></svg>',''])


if __name__ == "__main__":
    (HERE / "p1-calibration-comparison.svg").write_text(render(),encoding="utf-8")
