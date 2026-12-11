"""Generate the six repository workflow diagrams from docs/core-workflows.json."""
import html
import json
from pathlib import Path

DOCS = Path(__file__).resolve().parents[1] / "docs"
COLORS = {
    "base": ("#e1ebec", "#667e83"),
    "data": ("#e8ebde", "#727d5e"),
    "method": ("#ece5ef", "#816d89"),
    "decision": ("#f2e9da", "#8a7050"),
    "stop": ("#f0e2df", "#925f56"),
    "pending": ("#edeaeb", "#786d73"),
}


def render(key, spec):
    title, subtitle, rows, edges = spec
    if len(edges) != len(rows) - 1:
        raise ValueError(f"{key}: each gap needs an explicit routing policy")
    width, gutter, margin = 660, 26, 24
    y = 105
    positions = []
    cards = []
    for row in rows:
        parsed = [card.split("|") if card else None for card in row]
        h = 47 + (max(len(card) for card in parsed if card) - 2) * 25
        w = (width - 2 * margin - (len(row) - 1) * gutter) / len(row)
        placed = []
        for i, card in enumerate(parsed):
            x = margin + i * (w + gutter)
            placed.append((x + w / 2, y, y + h) if card else None)
            if card is None:
                continue
            kind, *labels = card
            fill, stroke = COLORS[kind]
            dash = ' stroke-dasharray="6 4"' if kind == "pending" else ""
            cards.append(f'<g><rect x="{x}" y="{y}" width="{w}" height="{h}" rx="10" fill="{fill}" stroke="{stroke}" stroke-width="1.6"{dash}/>')
            for j, label in enumerate(labels):
                size, weight = (20, 700) if j == 0 else (17, 400)
                cards.append(f'<text x="{x+14}" y="{y+30+j*25}" font-size="{size}" font-weight="{weight}">{html.escape(label)}</text>')
            cards.append("</g>")
        positions.append(placed)
        y += h + 33
    paths = []
    for a, b, kind in zip(positions[:-1], positions[1:], edges, strict=True):
        if kind == "-":
            continue
        pairs = zip(a, b) if kind == "l" else ((s, t) for s in a for t in b)
        for s, t in pairs:
            if s and t:
                x1, _, y1 = s
                x2, y2, _ = t
                mid = (y1 + y2) / 2
                paths.append(f'<path d="M{x1} {y1} V{mid} H{x2} V{y2-4}" marker-end="url(#arrow)"/>')
    if key.startswith("d-"):
        _, _, y0 = positions[1][0]
        _, y2, _ = positions[3][0]
        # Continue down the center gutter and branch to the lower outcomes.
        paths.append(f'<path d="M330 {y0} V{y2-16}"/>')
        for target in positions[3]:
            x, top, _ = target
            paths.append(f'<path d="M330 {top-16} H{x} V{top-4}" marker-end="url(#arrow)"/>')
    title = html.escape(title)
    body = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{y}" viewBox="0 0 {width} {y}" role="img" aria-label="{title}">',
        f"<title>{title}</title>",
        '<defs><marker id="arrow" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="6" markerHeight="6" orient="auto"><path d="M0 0 L8 4 L0 8Z" fill="#52646a"/></marker></defs>',
        f'<rect width="{width}" height="{y}" rx="14" fill="#f8f6f0"/>',
        '<g font-family="Noto Sans TC, Microsoft JhengHei, PingFang TC, sans-serif" fill="#252e32">',
        f'<text x="24" y="39" font-size="29" font-weight="700">{key[0].upper()}　{title}</text>',
        f'<text x="24" y="72" font-size="19">{html.escape(subtitle)}</text>',
        '<g fill="none" stroke="#52646a" stroke-width="2">',
        *dict.fromkeys(paths), "</g>", *cards, "</g></svg>",
    ]
    return "\n".join(body) + "\n"


if __name__ == "__main__":
    directory = DOCS / "figures"
    directory.mkdir(exist_ok=True)
    for name, spec in json.loads((DOCS / "core-workflows.json").read_bytes()).items():
        (directory / f"{name}.svg").write_text(render(name, spec), encoding="utf-8", newline="\n")
