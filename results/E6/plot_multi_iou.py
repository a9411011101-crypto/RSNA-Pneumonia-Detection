"""Render the official aggregate without reading private predictions."""
from pathlib import Path

from results.E6.plot_roi_pilot import text, write_svg
from src.e6_roi_pilot import read


def render(result, output):
    names = ("Q0","Q1","Q2","Q3")
    colors = ("#70859a","#5f8271","#a88873","#927d9f")
    arms = [result["arms"][n] for n in names]
    panels = [
        ("RSNA-style AP",.4,[a["detection"]["ap"] for a in arms]),
        ("高 IoU Candidate AP（>0.65）",.4,[a["high_iou_candidate_ap"] for a in arms]),
        ("背景 FP",80,[a["detection"]["fp_types"]["Background"] for a in arms]),
        ("低信心真命中｜5% 背景預算",8,[a["budget"]["0.05"]["hits"] for a in arms]),
    ]
    blocks=[text(25,32,"E6｜Multi-IoU Quality 四臂比較",22),
            text(25,58,"Train-only quality-dev｜1,067 張影像｜22,599 個候選")]
    for i,(label,ceiling,values) in enumerate(panels):
        y=94+110*i
        blocks.append(text(25,y,f"{label}（0–{ceiling:g}）"))
        for j,(v,color) in enumerate(zip(values,colors,strict=True)):
            top=y+10+j*18
            w=430*v/ceiling
            blocks.extend([text(25,top+12,names[j],12),
                f'<rect x="70" y="{top}" width="{w:.2f}" height="12" fill="{color}"/>',
                text(80+w,top+11,f"{v:.4f}" if i<2 else str(v),12)])
    return write_svg(output,"multi-iou-comparison.svg","Multi-IoU 四臂",635,520,blocks)


if __name__=="__main__":
    root=Path(__file__).resolve().parent
    render(read(root/"multi-iou-results.json"),root)
