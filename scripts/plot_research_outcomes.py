"""Build Phase 4 publication figures from existing frozen aggregate evidence."""
import csv
import html
import json
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PALETTE = {
    "neutral": "#59696e", "A": "#65764f", "B": "#775780", "F2": "#7a5071",
    "P1": "#516e84", "T1": "#8a524f", "T2": "#57797d", "D3": "#805b33",
    "Public": "#617c91", "Private": "#657a5d",
}
LABELS = {
    "E0-Historical": "E0 Historical †", "E1": "E1 †", "E7-A": "A",
    "E7-B": "B", "E7-LQ": "LQ 0.05", "E6-TTA": "T2", "E6-T1": "T1",
    "E6-D3": "D3", "E6-P1": "P1",
}


def read_json(path):
    return json.loads((ROOT / path).read_bytes())


def txt(x, y, value, size=16, *, bold=False, color="#273237", anchor="start"):
    weight = 700 if bold else 400
    return (f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" '
            f'fill="{color}" text-anchor="{anchor}">{html.escape(str(value))}</text>')


def bar(x, y, width, color):
    return f'<rect x="{x}" y="{y}" width="{width:.3f}" height="6" rx="3" fill="{color}"/>'


def line(x1, y1, x2, y2, color="#928b80", style=""):
    return f'<path d="M{x1:.2f} {y1:.2f} L{x2:.2f} {y2:.2f}" stroke="{color}" fill="none" {style}/>'


def point(x, y, color, name="", square=False):
    shape = (f'<rect x="{x-4:.2f}" y="{y-4:.2f}" width="8" height="8" rx="1"'
             if square else f'<circle cx="{x:.2f}" cy="{y:.2f}" r="4.5"')
    return shape + f' fill="{color}"><title>{html.escape(name)}</title></' + ("rect>" if square else "circle>")


def save(path, title, subtitle, h, pieces):
    content = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="660" height="{h}" viewBox="0 0 660 {h}" role="img" aria-label="{html.escape(title)}">',
        f'<title>{html.escape(title)}</title>',
        f'<rect width="660" height="{h}" rx="14" fill="#f8f6f0"/>',
        '<g font-family="Noto Sans TC, Microsoft JhengHei, PingFang TC, sans-serif">',
        txt(24, 38, title, 26, bold=True), txt(24, 68, subtitle, 17), *pieces, "</g></svg>",
    ]
    (ROOT / path).write_text("\n".join(content) + "\n", encoding="utf-8", newline="\n")


def score_name(key):
    return LABELS.get(key, key)


def model_color(key):
    return PALETTE.get(score_name(key), PALETTE["F2"] if key == "E5-F2" else PALETTE["neutral"])


def external(rows):
    notes = {
        "E7-A": "Balanced Research Best", "E7-B": "探索 Holdout AP 最佳；原 No-Go",
        "E5-F2": "Public Best", "E6-P1": "定點救援探索",
        "E6-T1": "固定分數位移對照", "E6-TTA": "前 Private Best",
        "E6-D3": "歷史 Private Best；Research Value",
    }
    pieces = [txt(24, 103, "方法", bold=True), txt(230, 103, "Public", bold=True, color=PALETTE["Public"]),
              txt(456, 103, "Private", bold=True, color=PALETTE["Private"])]
    for i, (key, row) in enumerate(rows.items()):
        y = 124 + i * 30
        color = model_color(key)
        pieces += [txt(24, y + 8, score_name(key), bold=key in notes, color=color)]
        if key in notes:
            pieces.append(txt(24, y + 23, notes[key], 11.5, color=color))
        for offset, metric in ((230, "public"), (456, "private")):
            val = Decimal(row[metric])
            pieces += [bar(offset, y + 6, float(val) / .15 * 110, PALETTE[metric.title()]),
                       txt(offset + 118, y + 13, f"{val:.5f}", bold=(key, metric) in {("E5-F2","public"),("E6-D3","private")})]
    y = 124 + len(rows) * 30 + 12
    pieces += [txt(24, y, "† 研究者歷史回報；其餘為截圖佐證的賽後評估。", 15),
               txt(24, y + 26, "每條長條由 0 起算；Public 與 Private 採相同 0–0.15 尺度。", 15)]
    y += 67
    pieces += [txt(24, y, "D3 歷史 Private 相較既有基準", 22, bold=True),
               txt(24, y + 30, "基準", bold=True), txt(280, y + 30, "絕對分差", bold=True),
               txt(470, y + 30, "相對基準增幅", bold=True)]
    best = Decimal(rows["E6-D3"]["private"])
    for i, key in enumerate(("E0-Historical", "E0-Rerun", "E1", "E6-P1", "E6-TTA"), 2):
        base = Decimal(rows[key]["private"])
        z = y + 29 * i
        pieces += [txt(24, z, score_name(key), color=model_color(key)),
                   txt(280, z, f"{best - base:+.5f}"),
                   txt(470, z, f"{(best / base - 1) * 100:+.2f}%")]
    pieces += [txt(24, y + 207, "分差僅描述歷史賽後結果；正式重訓為 Pending Formal Intake。", 15)]
    save("results/external/stage2-historical-comparison.svg", "Stage 2｜外部成績總覽",
         "Hidden Test 3,000 張｜Public／Private Score｜歷史提交與回報", y + 231, pieces)


def table(pieces, start, columns, rows, step=29):
    pieces += [txt(24, start, "指標", bold=True)]
    for x, name in columns:
        pieces += [txt(x, start, name, bold=True, color=PALETTE.get(name, PALETTE["neutral"]), anchor="end")]
    for i, (label, values) in enumerate(rows, 1):
        y = start + i * step
        pieces += [line(24, y + 8, 636, y + 8, "#ddd6cc"), txt(24, y, label)]
        pieces += [txt(x, y, value, anchor="end") for (x, _), value in zip(columns, values, strict=True)]


def interval(pieces, y, label, estimate, ci, limits, color):
    left, right = 274, 630
    scale = lambda value: left + (value - limits[0]) / (limits[1] - limits[0]) * (right - left)
    pieces += [txt(24, y, label, 16, bold=True),
               txt(24, y + 22, f"{estimate:+.6f}  [{ci[0]:+.6f}, {ci[1]:+.6f}]", 14),
               line(scale(0), y - 18, scale(0), y + 26, "#927366", 'stroke-dasharray="4 3"'),
               line(scale(ci[0]), y + 4, scale(ci[1]), y + 4, color, 'stroke-width="3"'),
               line(scale(ci[0]), y - 2, scale(ci[0]), y + 10, color),
               line(scale(ci[1]), y - 2, scale(ci[1]), y + 10, color),
               point(scale(estimate), y + 4, color, label)]


def holdout():
    source = read_json("results/E6/tta-external-results.json")["validation"]["held_out"]
    bg = read_json("results/E6/background-ap-diagnostic.json")["partitions"]["held_out"]["transitions"]["TTA_vs_A"]
    m = source["metrics"]
    names = ("A","T1","T2")
    rows = []
    for k, label in (("ap","RSNA-style AP"),("precision","Precision"),("recall","Overall Recall"),("f1","F1")):
        rows.append((label,[f"{m[n][k]:.6f}" if k=="ap" else f"{m[n][k]:.2%}" for n in names]))
    for sz in ("Small","Medium","Large"):
        gt = m["A"]["size"][sz]["gt"]
        rows.append((f"{sz} Recall（GT {gt}）", [f"{m[n]['size'][sz]['recall']:.2%}" for n in names]))
    for k, label in (("Background","背景 FP"),("Duplicate","重複 FP"),("Localization","定位 FP")):
        rows.append((label,[str(m[n]["fp_types"][k]) for n in names]))
    rows.append(("TP／FP／FN",["／".join(str(m[n][k]) for k in ("tp","fp","fn")) for n in names]))
    pieces = []
    table(pieces, 104, list(zip((350, 487, 631), names)), rows)
    pieces += [txt(24, 465, "T2 相對 A 的病灶增失", 20, bold=True),
               txt(24, 491, f"新增 {bg['gain']}／流失 {bg['loss']} GT；Small 新增 {bg['Small_gain']}。"),
               txt(24, 516, f"高 IoU（>0.65）新增 {bg['high_iou_gain']}／流失 {bg['high_iou_loss']}。"),
               txt(24, 556, "ΔAP（左方 − 右方）與配對 95% CI｜虛線為 0", 20, bold=True)]
    for i, (left, right, key) in enumerate((("T1","A","control_vs_A"),("T2","A","T2_vs_A"),
                                             ("T2","T1","T2_vs_control"))):
        interval(pieces, 596 + 58 * i, f"{left} − {right}", m[left]["ap"] - m[right]["ap"],
                 source["paired_bootstrap"][key]["ci95"], (-.028, .006), PALETTE[left])
    pieces += [txt(24, 772, "20,000 次配對分層 bootstrap（seed 42）；歷史 Holdout 曾重複使用。", 14)]
    save("results/E6/tta-holdout-evidence.svg", "A／T1／T2｜共同 Holdout 取捨",
         f"固定 Holdout {source['images']:,} 張｜病灶診斷 IoU ≥ 0.50", 800, pieces)


def d3_evidence():
    s = read_json("results/E6/tfm01-calibration.json")
    loc = read_json("results/E6/tta-localization.json")
    a, b = (s["reports"][n] for n in ("D0","D3"))
    assert a["ap"] == loc["reports"]["D0"]["ap"] and s["sources"]["split"] == loc["sources"]["split"]
    rows = [
        ("RSNA-style AP",[f"{r['ap']:.6f}" for r in (a,b)]),
        ("高 IoU（>0.65）命中",[r["high_iou_hits"] for r in (a,b)]),
        ("保留 TTA 新命中",[r["tta_new_retained"] for r in (a,b)]),
        ("對 T2 新增／流失 GT",["基準",f"{sum(b['gains'].values())}／{sum(b['losses'].values())}"]),
    ]
    pieces = []
    table(pieces, 105, [(405,"T2"),(630,"D3")], rows)
    pieces += [txt(24, 254, "Calibration ΔAP 相對 T2｜配對 95% CI", 20, bold=True)]
    interval(pieces, 291, "D3 固定中點", b["ap"]-a["ap"], s["paired"]["D3_vs_D0"]["ci95"],
             (-.001,.009), PALETTE["D3"])
    interval(pieces, 343, "D2 GT Oracle（不可部署）", loc["reports"]["D2"]["ap"]-a["ap"],
             loc["bootstrap"]["D2_vs_D0"]["ci95"], (-.001,.009), PALETTE["B"])
    same = loc["same_lesion"]
    pieces += [txt(24, 391, f"同病灶配對 {same['n']}：原圖較佳 {same['original_better']}、翻轉較佳 {same['flip_better']}。"),
               txt(24, 417, f"移動 {s['changes']['moved']:,} 框；保留原浮點寬高、分數及順序。"),
               txt(24, 463, "中心中點示意｜合成幾何，無病例影像", 20, bold=True)]
    # Hypothetical equal-size boxes make the center shift visible.
    for x, color in ((85, PALETTE["T2"]), (257, PALETTE["neutral"]), (171, PALETTE["D3"])):
        dashed = ' stroke-dasharray="6 4"' if x == 257 else ""
        pieces.append(f'<rect x="{x}" y="487" width="144" height="70" fill="none" stroke="{color}" stroke-width="2.5"{dashed}/>')
        pieces.append(point(x+72, 522, color))
    pieces += [txt(24, 588, "原圖中心", color=PALETTE["T2"]), txt(182, 588, "D3 中點", color=PALETTE["D3"]),
               txt(325, 588, "逆映射後翻轉中心（虛線）", color=PALETTE["neutral"]),
               txt(24, 620, "原研究判定 Research Value，未達高 IoU 增量與召回護欄。", 15)]
    save("results/E6/tfm01-position-evidence.svg", "D3｜定位介入與 Oracle 界線",
         f"固定 Calibration {s['images']:,} 張｜D3 無獨立 Holdout", 647, pieces)


def associations(rows):
    data = {k: r for k, r in rows.items() if r["holdout"]}
    pieces = []
    for i, metric in enumerate(("public", "private")):
        y = 99 + 242 * i
        ylo, yhi = ((.035,.10) if metric == "public" else (.10,.145))
        xlo,xhi = .16,.23
        xp = lambda value: 67 + 552*(value-xlo)/(xhi-xlo)
        yp = lambda value: y+166 - 126*(value-ylo)/(yhi-ylo)
        pieces += [txt(24, y+17, metric.title()+" Score", 20, bold=True)]
        for v in (ylo,(ylo+yhi)/2,yhi):
            pieces += [line(67,yp(v),619,yp(v),"#d4cbc1"),txt(59,yp(v)+5,f"{v:.3f}",13,anchor="end")]
        for v in (.16,.18,.20,.22):
            pieces += [txt(xp(v),y+187,f"{v:.2f}",13,anchor="middle")]
        for key,row in data.items():
            color=model_color(key)
            pieces.append(point(xp(float(row["holdout"])),yp(float(row[metric])),color,key,
                                square=color!=PALETTE["neutral"]))
        pieces += [txt(344, y+210, "共同 Holdout RSNA-style AP", 15, anchor="middle")]
    for i, name in enumerate(("A","B","F2","P1","T1","T2")):
        x=26+101*i
        pieces += [point(x,594,PALETTE[name],name,square=True),txt(x+12,599,name)]
    pieces += [txt(24,629,"灰圓為其餘方法。兩版 E0 與 D3 缺共同 Holdout，排除。",15),
               txt(24,652,"方法共享模型與樣本；排名關係僅供描述，官方評分等價仍未確立。",14)]
    save("results/external/holdout-external-pairs.svg","內部 AP 與外部 Score",
         f"共同 Holdout 2,669 張；外部 Test 3,000 張｜{len(data)} 組成對方法",680,pieces)


if __name__ == "__main__":
    with (ROOT / "results/external/current_scores.csv").open(encoding="utf-8", newline="") as f:
        scores = {row["method"]: row for row in csv.DictReader(f)}
    external(scores)
    holdout()
    d3_evidence()
    associations(scores)
