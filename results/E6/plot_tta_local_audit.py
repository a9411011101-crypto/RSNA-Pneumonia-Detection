"""Draw the exploratory paired intervals from the public audit."""
import json
from pathlib import Path

from results.E6.plot_roi_pilot import line, text, write_svg


def render(audit, summary, output):
    t1,t2 = (summary["arms"][arm] for arm in ("T1","T2"))
    blocks = [text(25,34,"E6｜T2 對 T1 的配對差異",22),
              text(25,60,"Train-only quality-dev｜1,067 張｜1,000 次配對重抽樣")]
    for i,(key,name,estimate) in enumerate((
        ("ap","RSNA-style AP",t2["detection"]["ap"]-t1["detection"]["ap"]),
        ("tail","5% 背景 FP 預算｜低信心真命中率",t2["budget"]["0.05"]["recall"]-t1["budget"]["0.05"]["recall"]),
    )):
        y = 105+90*i
        lo,hi = audit["intervals"][key]["ci975"]
        limit = 1.1*max(abs(lo),abs(hi))
        x = lambda value: 335+240*value/limit
        blocks.extend([text(25,y,name),line(x(0),y+12,x(0),y+40,"#78858a"),
                       line(x(lo),y+25,x(hi),y+25,"#62826e",4),
                       f'<circle cx="{x(estimate)}" cy="{y+25}" r="5" fill="#a88873"/>',
                       text(25,y+57,f"差值 {estimate:+.4f}｜探索性 97.5% CI [{lo:+.4f}, {hi:+.4f}]")])
    return write_svg(output,"tta-local-ci.svg","TTA 配對不確定性",650,285,blocks)


if __name__ == "__main__":
    root = Path(__file__).resolve().parent
    render(json.loads((root/"tta-local-audit.json").read_bytes()),
           json.loads((root/"tta-v11-summary.json").read_bytes()),root)
