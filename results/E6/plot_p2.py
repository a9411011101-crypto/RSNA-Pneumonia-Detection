from pathlib import Path
from html import escape
import json
P=Path(__file__).parent
d=json.loads((P/'p2-source-funnel.json').read_bytes())['counts']
rows=[('E4-H Confidence >0.10',d['confidence']),('預測框面積符合上限',d['area']),('與 A 輸出 IoU <0.20',d['A_exclusion']),('與完整 E1 封存 IoU <0.50',d.get('E1_exclusion',0))]
svg=['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 760 288"><title>E6 P2 固定候選篩選</title><rect width="760" height="288" fill="#f4f1ec"/><g font-family="Noto Sans TC, Microsoft JhengHei, sans-serif" fill="#293c45"><text x="24" y="36" font-size="24">E6 P2｜獨立小框救援候選篩選</text><text x="24" y="66" font-size="15">Calibration 2,668 張 · E4-H 原始候選框數 · 固定順序</text>']
for i,(label,n) in enumerate(rows):
 y=86+39*i
 svg += [f'<text x="24" y="{y+17}" font-size="16">{escape(label)}</text>',f'<rect x="300" y="{y}" width="{380*n/d["confidence"]:.3f}" height="23" rx="4" fill="#7e9890"/>',f'<text x="704" y="{y+17}" font-size="16">{n}</text>']
svg += ['<text x="24" y="268" font-size="16">E2 交叉確認無可驗證候選 · 三臂 AP 均為 0.194293 · ΔAP 95% CI [0, 0]</text></g></svg>']
(P/'p2-calibration-comparison.svg').write_text('\n'.join(svg)+'\n',encoding='utf-8')
