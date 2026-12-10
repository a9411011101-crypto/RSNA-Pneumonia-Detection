"""Publish aggregate diagnostics and regenerate the four Calibration figures."""

import argparse
from html import escape
import json
from pathlib import Path

HERE = Path(__file__).parent
SUMMARY = HERE / "e1-transfer-complement-summary.json"
COLORS = ("#678477", "#ad817a", "#8586a1")


def publish(private):
    data = json.loads(private.read_bytes())
    for arm in data["association"].values():
        for key, group in arm["groups"].items():
            if group["images"] < 5:
                arm["groups"][key] = {name:group[name] for name in ("boxes","images")}
            else:
                for field in ("E5_by_size","E5_by_label"):
                    for subgroup in group[field].values():
                        if subgroup["images"] < 5:
                            subgroup.pop("E5")
    SUMMARY.write_text(json.dumps(data,indent=2,allow_nan=False)+"\n",encoding="utf-8")


def label(x,y,value,size=12):
    return f'<text x="{x}" y="{y}" font-size="{size}">{escape(str(value))}</text>'


def panel(x, title, values, maximum=None, color=COLORS[0], fmt="g"):
    yield label(x,74,title,17)
    maximum = maximum or max(v for _,v in values) or 1
    for index,(name,value) in enumerate(values):
        y=107+index*24
        yield label(x,y,name)
        yield f'<rect x="{x+166}" y="{y-11}" width="{240*value/maximum:.2f}" height="12" fill="{color}"/>'
        yield label(x+415,y,format(value,fmt))


def save(name,title,sections):
    foot="e7-lq-e5-calibration-diagnostics-v1 | Calibration 2,668 張"
    contents=label(24,37,title,24)+"".join(part for section in sections for part in section)+label(24,371,foot)
    (HERE/f"lq-e5-{name}.svg").write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1030 390" role="img">'
        f'<title>{escape(title)}</title><rect width="1030" height="390" rx="12" fill="#fbfaf6"/>'
        '<g font-family="Noto Sans TC, Microsoft JhengHei, sans-serif" fill="#26353f">'
        +contents+'</g></svg>\n',encoding="utf-8")


def ranges(arm):
    names=("gained_GT","added_Background","A_TP","A_Background","removed_Duplicate","new_image_boxes")
    labels=("新增命中","新增背景 FP","A 原 TP","A 原背景 FP","移除 Duplicate","原無框新增候選")
    yield label(24,74,"E5 sigmoid｜P05–P95 與四分位距",17)
    for i,(name,caption) in enumerate(zip(names,labels,strict=True)):
        q=arm["groups"][name]["E5_boxes"]
        y=107+i*25
        yield label(24,y,caption)
        for lo,hi,width in (("p05","p95",2),("q1","q3",7)):
            yield f'<path d="M{170+265*q[lo]:.2f} {y-4} H{170+265*q[hi]:.2f}" stroke="{COLORS[2]}" stroke-width="{width}"/>'
        yield f'<circle cx="{170+265*q["median"]:.2f}" cy="{y-4}" r="4" fill="#374b42"/>'
        yield label(446,y,f'{q["median"]:.3f}')


def separation(results):
    yield label(540,74,"新增命中保留率 × 新增背景去除率",17)
    yield '<path d="M575 98 V305 H960" stroke="#52636c" fill="none"/>'
    yield label(568,323,"0")
    yield label(943,323,"100%")
    yield label(534,99,"100%")
    yield label(540,346,"候選框與影像曲線重合（7 陽性，25 背景）")
    for keep,remove in results["curve"]:
        yield f'<circle cx="{575+385*keep:.2f}" cy="{305-207*remove:.2f}" r="3" fill="{COLORS[1]}"/>'


def main():
    d=json.loads(SUMMARY.read_bytes())
    arm=d["association"]["0.05"]
    bg=arm["groups"]["added_Background"]
    kinds=("TP","Background","Duplicate","Localization")
    save("attribution","候選框增減與背景誤報機制",
         [panel(24,"各類別增加／移除（0.05，單位為框）",
                [(f"{kind} {word}",arm["totals"][f"{key}_{kind}"]) for kind in kinds
                 for key,word in (("gain","增加"),("loss","移除"))]),
          panel(540,"0.05 新增背景 FP（n=25，類別可重疊）",
                [("跨越入場門檻",bg["mechanisms"]["new entry"]),("A 原先無框",bg["flags"]["previously_empty"]),
                 ("重疊 IoU >0.50",bg["flags"]["overlap_competition"]),("孤立候選",bg["flags"].get("isolated",0))],
                color=COLORS[1])])
    save("separation","E5 分數分布與可分離程度",[ranges(arm),separation(arm["separation"]["image"])])
    small=arm["small"]
    save("bottlenecks","Small 病灶瓶頸與特徵外推",
         [panel(24,"0.05 Small GT（337 個）",
                [(title,small.get(f"LQ_{status}",0)) for title,status in
                 (("已命中","matched"),("信心入場","entry"),("定位不足","localization"),("衰減／最終門檻","decay"),
                  ("配對競爭","pairing"),("無候選","no_candidate"))]),
          panel(540,"E1 特徵 |z| > 8（跨特徵可能重複）",
                [(name,f["abs_z_gt_8"]) for name,f in d["distribution"]["features"].items()],color=COLORS[2])])
    oracle=d["oracle"]
    save("oracle","GT 輔助 Oracle｜不可部署",
         [panel(24,"RSNA-style AP",[(k,v["ap"]) for k,v in oracle.items()],max(v["ap"] for v in oracle.values()),
                fmt=".6f"),
          panel(540,"Small 命中數",[(k,v["size"]["Small"]["tp"]) for k,v in oracle.items()],337)])


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--private-summary",type=Path)
    args=parser.parse_args()
    if args.private_summary:
        publish(args.private_summary)
    main()
