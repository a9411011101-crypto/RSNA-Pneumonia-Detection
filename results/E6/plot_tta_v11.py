"""Regenerate the TTA comparison from the public aggregate."""
import json
from pathlib import Path

from results.E6.plot_roi_pilot import SERIES, text, write_svg


def render(summary, output):
    arms = [summary["arms"][arm] for arm in ("T0", "T1", "T2")]
    panels = [
        ("RSNA-style AP", .20, [a["detection"]["ap"] for a in arms]),
        ("Small Recall", .10, [a["detection"]["size"]["Small"]["recall"] for a in arms]),
        ("Background FP", 100, [a["detection"]["fp_types"]["Background"] for a in arms]),
        ("低信心真命中｜5% 背景 FP 預算", 10, [a["budget"]["0.05"]["hits"] for a in arms]),
    ]
    blocks = [text(25,33,"E6 TTA v1.1｜原框對照",22),
              text(25,58,"Train-only quality-dev｜1,067 張影像｜22,599 個候選")]
    for i,(label, ceiling, values) in enumerate(panels):
        y = 92+93*i
        blocks.append(text(25,y,f"{label}  [0–{ceiling:g}]"))
        for j,(value,color) in enumerate(zip(values,SERIES.values(),strict=True)):
            top = y+9+19*j
            width = 420*value/ceiling
            value_text = f"{value:.4f}" if i<2 else str(value)
            blocks.extend([text(28,top+12,f"T{j}",12),
                           f'<rect x="74" y="{top}" width="{width:.2f}" height="12" fill="{color}"/>',
                           text(83+width,top+11,value_text,12)])
    return write_svg(output,"tta-v11-comparison.svg","E6 TTA v1.1 原框對照",610,470,blocks)


if __name__ == "__main__":
    root = Path(__file__).resolve().parent
    render(json.loads((root/"tta-v11-summary.json").read_bytes()),root)
