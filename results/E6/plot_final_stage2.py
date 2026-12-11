"""Generate the final external score comparison from accepted receipts."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def main():
    final = json.loads((ROOT / "final-stage2-external-score.json").read_bytes())
    t2 = json.loads((ROOT / "tta-external-score.json").read_bytes())
    rows = [
        ("T1", final["submissions"][0]["public"], final["submissions"][0]["private"]),
        ("T2", t2["public"], t2["private"]),
        ("D3", final["submissions"][1]["public"], final["submissions"][1]["private"]),
    ]
    lines = [
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 630 270" role="img">',
        '<title>Kaggle Stage 2 賽後外部評估</title>',
        '<rect width="630" height="270" rx="12" fill="#f4f1eb"/>',
        '<g fill="#303738" font-family="Noto Sans TC, Microsoft JhengHei, sans-serif">',
        '<text x="22" y="30" font-size="20">Kaggle Stage 2 賽後外部評估</text>',
        '<text x="22" y="56" font-size="14">灰藍：Public　灰綠：Private　虛線：Private 目標 0.15000</text>',
        '<path d="M 510 66 V 225" stroke="#756552" stroke-dasharray="4 3"/>',
    ]
    for index, (name, public, private) in enumerate(rows):
        top = 76 + 50 * index
        lines.append(f'<text x="24" y="{top + 17}" font-size="16">{name}</text>')
        for offset, value, color in [(0, public, "#869da9"), (19, private, "#80978b")]:
            y = top + offset
            width = float(value) * 2800
            lines.append(f'<rect x="90" y="{y}" width="{width:.3f}" height="14" rx="3" fill="{color}"/>')
            lines.append(f'<text x="{98 + width:.3f}" y="{y + 12}" font-size="13">{float(value):.5f}</text>')
    lines += [
        '<path d="M 90 235 H 510" stroke="#676c6a"/>',
        '<text x="90" y="255" font-size="12">0</text>',
        '<text x="510" y="255" text-anchor="middle" font-size="12">0.15</text>',
        '</g></svg>',
    ]
    (ROOT / "final-stage2-scores.svg").write_bytes(("\n".join(lines) + "\n").encode())


if __name__ == "__main__":
    main()
