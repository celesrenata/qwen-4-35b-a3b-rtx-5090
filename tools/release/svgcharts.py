"""Minimal dependency-free SVG charts for the FOXFIRE release (bar and line charts). Bars carry a status that selects the fill:
measured = solid blue, historical = grey, experimental = orange (hatched outline), unmeasured = white with a dashed outline."""
from html import escape

FILL = {"measured": "#2f6fdb", "historical": "#8a8f98", "experimental": "#e08a1e", "unmeasured": "#ffffff"}


def _svg(w, h, body, title):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" font-family="Helvetica,Arial,sans-serif" font-size="12">\n'
            f'<rect width="{w}" height="{h}" fill="#ffffff"/>\n<text x="{w/2}" y="22" text-anchor="middle" font-size="15" font-weight="bold">{escape(title)}</text>\n{body}</svg>\n')


def bars(path, title, items, unit="", ymax=None, w=720, h=360, note=""):
    """items: list of (label, value or None, status, annotation)"""
    left, right, top, bottom = 70, 20, 40, 90
    pw, ph = w - left - right, h - top - bottom
    vals = [v for _, v, _, _ in items if v is not None]
    ymax = ymax or (max(vals) * 1.15 if vals else 1)
    n = len(items)
    bw = pw / n * 0.62
    out = [f'<line x1="{left}" y1="{top}" x2="{left}" y2="{top+ph}" stroke="#444"/>', f'<line x1="{left}" y1="{top+ph}" x2="{left+pw}" y2="{top+ph}" stroke="#444"/>']
    for k in range(5):
        v = ymax * k / 4
        y = top + ph - ph * k / 4
        out.append(f'<line x1="{left}" y1="{y:.1f}" x2="{left+pw}" y2="{y:.1f}" stroke="#ddd"/><text x="{left-6}" y="{y+4:.1f}" text-anchor="end">{v:,.0f}</text>')
    for i, (lab, v, st, ann) in enumerate(items):
        cx = left + pw * (i + 0.5) / n
        x = cx - bw / 2
        if v is None:
            out.append(f'<rect x="{x:.1f}" y="{top+ph-24}" width="{bw:.1f}" height="24" fill="#fff" stroke="#999" stroke-dasharray="4 3"/><text x="{cx:.1f}" y="{top+ph-8}" text-anchor="middle" fill="#777">not measured</text>')
        else:
            hh = ph * v / ymax
            stroke = "#c36a00" if st == "experimental" else ("#999" if st == "unmeasured" else "none")
            dash = ' stroke-dasharray="5 3"' if st in ("experimental", "unmeasured") else ""
            out.append(f'<rect x="{x:.1f}" y="{top+ph-hh:.1f}" width="{bw:.1f}" height="{hh:.1f}" fill="{FILL[st]}" stroke="{stroke}"{dash}/>')
            out.append(f'<text x="{cx:.1f}" y="{top+ph-hh-5:.1f}" text-anchor="middle" font-weight="bold">{v:,.1f}{unit}</text>' if v < 100 and v != int(v) else f'<text x="{cx:.1f}" y="{top+ph-hh-5:.1f}" text-anchor="middle" font-weight="bold">{v:,.0f}{unit}</text>')
            if ann:
                out.append(f'<text x="{cx:.1f}" y="{top+ph-hh-19:.1f}" text-anchor="middle" fill="#555" font-size="10">{escape(ann)}</text>')
        for j, part in enumerate(lab.split("\n")):
            out.append(f'<text x="{cx:.1f}" y="{top+ph+16+13*j}" text-anchor="middle">{escape(part)}</text>')
    lx = left
    for st in ("measured", "historical", "experimental", "unmeasured"):
        out.append(f'<rect x="{lx}" y="{h-22}" width="12" height="12" fill="{FILL[st]}" stroke="#999"/><text x="{lx+16}" y="{h-12}">{st}</text>')
        lx += 110
    if note:
        out.append(f'<text x="{w-right}" y="{h-12}" text-anchor="end" fill="#555" font-size="10">{escape(note)}</text>')
    open(path, "w").write(_svg(w, h, "\n".join(out), title))


def lines(path, title, xs, series, xlabel="", unit="", w=720, h=360, logx=False):
    """series: list of (label, [values aligned to xs, None allowed], color)"""
    import math
    left, right, top, bottom = 70, 120, 40, 60
    pw, ph = w - left - right, h - top - bottom
    vals = [v for _, vs, _ in series for v in vs if v is not None]
    ymax = max(vals) * 1.12 if vals else 1
    fx = (lambda x: math.log(x)) if logx else (lambda x: x)
    x0, x1 = fx(min(xs)), fx(max(xs))
    X = lambda x: left + pw * (fx(x) - x0) / (x1 - x0 or 1)
    Y = lambda v: top + ph - ph * v / ymax
    out = [f'<line x1="{left}" y1="{top}" x2="{left}" y2="{top+ph}" stroke="#444"/>', f'<line x1="{left}" y1="{top+ph}" x2="{left+pw}" y2="{top+ph}" stroke="#444"/>']
    for k in range(5):
        v = ymax * k / 4
        out.append(f'<line x1="{left}" y1="{Y(v):.1f}" x2="{left+pw}" y2="{Y(v):.1f}" stroke="#ddd"/><text x="{left-6}" y="{Y(v)+4:.1f}" text-anchor="end">{v:,.0f}</text>')
    for x in xs:
        out.append(f'<text x="{X(x):.1f}" y="{top+ph+16}" text-anchor="middle">{x:,}</text><line x1="{X(x):.1f}" y1="{top+ph}" x2="{X(x):.1f}" y2="{top+ph+4}" stroke="#444"/>')
    out.append(f'<text x="{left+pw/2}" y="{h-12}" text-anchor="middle">{escape(xlabel)}</text>')
    for si, (lab, vs, col) in enumerate(series):
        pts = [(X(x), Y(v)) for x, v in zip(xs, vs) if v is not None]
        out.append(f'<polyline fill="none" stroke="{col}" stroke-width="2.5" points="' + " ".join(f"{a:.1f},{b:.1f}" for a, b in pts) + '"/>')
        for a, b in pts:
            out.append(f'<circle cx="{a:.1f}" cy="{b:.1f}" r="3.5" fill="{col}"/>')
        out.append(f'<rect x="{left+pw+10}" y="{top+8+18*si}" width="12" height="12" fill="{col}"/><text x="{left+pw+26}" y="{top+18+18*si}">{escape(lab)}</text>')
    open(path, "w").write(_svg(w, h, "\n".join(out), title))
