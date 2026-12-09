"""SVG horizontal-bar rendering for the eval charts page (stdlib only)."""

import html
import math

Row = tuple[str, list[float | None]]


def nice_max(value: float) -> float:
    """Smallest 1/2/2.5/5 x 10^k at or above value, so axis ticks are round."""
    step = 10 ** math.floor(math.log10(value)) if value > 0 else 1.0
    return next(m * step for m in (1, 2, 2.5, 5, 10) if m * step >= value)


def bars(
    title: str, note: str, series: list[str], rows: list[Row], fmt: str, unit: str = ""
) -> str:
    width, label_w, bar_h = 760, 250, 18
    row_h = 30 if len(series) == 1 else len(series) * (bar_h + 2) + 14  # room for every bar
    top = 100.0 if unit == "%" else nice_max(max(v for _, r in rows for v in r if v is not None))
    plot_w = width - label_w - 80
    svg = [f'<svg viewBox="0 0 {width} {len(rows) * row_h + 24}" role="img" '
           f'aria-label="{html.escape(title)}">']  # fmt: skip
    for gx in range(5):
        x = label_w + plot_w * gx / 4
        svg.append(
            f'<line class="grid" x1="{x:.1f}" x2="{x:.1f}" y1="0" y2="{len(rows) * row_h}"/>'
        )
        v = top * gx / 4
        tick = (f"{v:,.0f}" if v == int(v) else f"{v:g}") + (unit if unit == "%" else "")
        svg.append(f'<text class="tick" x="{x:.1f}" y="{len(rows) * row_h + 16}">{tick}</text>')
    for i, (label, vals) in enumerate(rows):
        y0 = i * row_h + (row_h - bar_h * len(vals) - 2 * (len(vals) - 1)) / 2
        svg.append(f'<text class="label" x="{label_w - 10}" y="{i * row_h + row_h / 2 + 4}">'
                   f"{html.escape(label)}</text>")  # fmt: skip
        for s, value in enumerate(vals):
            y = y0 + s * (bar_h + 2)
            if value is None:
                svg.append(f'<text class="na" x="{label_w + 4}" y="{y + 13}">not run</text>')
                continue
            w = max(2.0, plot_w * value / top)
            tip = f"{label} · {series[s]}: {format(value, fmt)}{unit}"
            svg.append(f'<path class="s{s}" d="{_bar(label_w, y, w, bar_h)}"><title>'
                       f"{html.escape(tip)}</title></path>")  # fmt: skip
            svg.append(f'<text class="value" x="{label_w + w + 6:.1f}" y="{y + 13}">'
                       f"{format(value, fmt)}{unit}</text>")  # fmt: skip
    svg.append(
        f'<line class="axis" x1="{label_w}" x2="{label_w}" y1="0" y2="{len(rows) * row_h}"/>'
    )
    svg.append("</svg>")
    return _figure(title, note, series, rows, fmt, unit, "".join(svg))


def _bar(x: float, y: float, w: float, h: float, r: float = 4.0) -> str:
    """Square at the baseline, 4px rounded data-end."""
    r = min(r, w / 2, h / 2)
    return (f"M{x},{y} H{x + w - r:.1f} Q{x + w:.1f},{y} {x + w:.1f},{y + r} "
            f"V{y + h - r} Q{x + w:.1f},{y + h} {x + w - r:.1f},{y + h} H{x} Z")  # fmt: skip


def _figure(title: str, note: str, series: list[str], rows: list[Row], fmt: str, unit: str,
            svg: str) -> str:  # fmt: skip
    legend = (
        ""
        if len(series) == 1
        else '<div class="legend">'
        + "".join(
            f'<span><i class="k{s}"></i>{html.escape(n)}</span>' for s, n in enumerate(series)
        )
        + "</div>"
    )
    head = "".join(f"<th>{html.escape(n)}</th>" for n in series)
    body = "".join(
        f"<tr><td>{html.escape(label)}</td>"
        + "".join(f"<td>{'—' if v is None else format(v, fmt) + unit}</td>" for v in vals) + "</tr>"
        for label, vals in rows)  # fmt: skip
    return (f'<section><h2>{html.escape(title)}</h2><p class="note">{note}</p>{legend}{svg}'
            f"<details><summary>Table</summary><table><tr><th></th>{head}</tr>{body}</table>"
            "</details></section>")  # fmt: skip
