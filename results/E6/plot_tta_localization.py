"""Render the paired AP intervals from the public diagnostic summary."""
from pathlib import Path
import json

root = Path(__file__).parent
data = json.loads((root/"tta-localization.json").read_bytes())
parts = ['<svg xmlns="http://www.w3.org/2000/svg" width="720" height="222" viewBox="0 0 720 222">',
         '<rect width="720" height="222" fill="#faf7f2"/>',
         '<g font-family="Noto Sans TC, Microsoft JhengHei, sans-serif" fill="#383d42">',
         '<text x="24" y="33" font-size="21">固定框數與分數後的定位 AP 差異</text>',
         '<text x="24" y="57" font-size="14">Calibration 2,668 張｜較正式 TTA 的 ΔAP 與配對 95% CI</text>']
x = lambda value: 300 + 39000*value
parts.append('<path d="M300 75V183" stroke="#969096" stroke-dasharray="4 4"/>')
for y, arm, key, label, color in (
        (105, "D1", "control_vs_D0", "較高 confidence", "#8b8297"),
        (156, "D2", "D2_vs_D0", "同病灶 Oracle", "#657e73")):
    lo, hi = data["bootstrap"][key]["ci95"]
    effect = data["reports"][arm]["ap"] - data["reports"]["D0"]["ap"]
    parts += [f'<text x="24" y="{y+5}" font-size="16">{label}</text>',
              f'<path d="M{x(lo):.2f} {y}H{x(hi):.2f}" stroke="{color}" stroke-width="4"/>',
              f'<circle cx="{x(effect):.2f}" cy="{y}" r="6" fill="{color}"/>',
              f'<text x="645" y="{y+5}" font-size="14">{effect:+.5f}</text>']
for value in (-.002, 0, .002, .004, .006, .008):
    parts.append(f'<text x="{x(value):.1f}" y="202" text-anchor="middle" font-size="13">{value:.3f}</text>')
parts.append('</g></svg>')
(root/"tta-localization.svg").write_text("\n".join(parts)+"\n", encoding="utf-8")
