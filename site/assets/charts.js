// Small SVG charts: horizontal bars, lines over a few x points, scatter. Colours are CSS variables.
import { hover, svgEl } from "./core.js";

const paint = (el, color) => { el.style.fill = color; return el; };

/**
 * rows: [{label, value, color?, note?, highlight?}], opts: {max, format, width, labelWidth}
 */
export function hbars(container, rows, opts = {}) {
  const { max = Math.max(...rows.map((r) => r.value)), format = (v) => v, labelWidth = 230 } = opts;
  const width = opts.width || 760, rowH = 30, top = 4;
  const height = top + rows.length * rowH + 4;
  const plot = width - labelWidth - 70;
  container.replaceChildren();
  const svg = svgEl("svg", { viewBox: `0 0 ${width} ${height}`, class: "chart", role: "img",
    "aria-label": opts.title || "bar chart" }, container);
  rows.forEach((r, i) => {
    const y = top + i * rowH;
    const g = svgEl("g", {}, svg);
    const label = svgEl("text", { x: labelWidth - 10, y: y + 19, "text-anchor": "end" }, g);
    label.textContent = r.label;
    if (r.highlight) label.style.fill = "var(--ink)", label.style.fontWeight = 600;
    svgEl("rect", { x: labelWidth, y: y + 6, width: plot, height: 18, rx: 3 }, g).style.fill = "var(--rule)";
    g.querySelector("rect:last-of-type").style.opacity = 0.35;
    const w = Math.max(1, (r.value / max) * plot);
    const bar = paint(svgEl("rect", { x: labelWidth, y: y + 6, width: 0, height: 18, rx: 3 }, g),
      r.color || "var(--base)");
    requestAnimationFrame(() => { bar.style.transition = "width .6s ease"; bar.setAttribute("width", w); });
    const val = svgEl("text", { x: labelWidth + w + 8, y: y + 19, class: "val" }, g);
    val.textContent = format(r.value);
    if (r.note) hover(g, r.note);
  });
  return svg;
}

/**
 * series: [{name, color, values: [..], dash?}], xs: labels, opts: {min, max, format, height}
 */
export function lines(container, series, xs, opts = {}) {
  const width = opts.width || 760, height = opts.height || 300;
  const pad = { l: 48, r: opts.endLabels === false ? 20 : 130, t: 14, b: 34 };
  const { min = 0, max = 1, format = (v) => v } = opts;
  const x = (i) => pad.l + (i / (xs.length - 1)) * (width - pad.l - pad.r);
  const y = (v) => pad.t + (1 - (v - min) / (max - min)) * (height - pad.t - pad.b);
  container.replaceChildren();
  const svg = svgEl("svg", { viewBox: `0 0 ${width} ${height}`, class: "chart", role: "img",
    "aria-label": opts.title || "line chart" }, container);
  for (let t = 0; t <= 4; t++) {
    const v = min + ((max - min) * t) / 4;
    svgEl("line", { x1: pad.l, x2: width - pad.r, y1: y(v), y2: y(v), class: "axis" }, svg);
    svgEl("text", { x: pad.l - 8, y: y(v) + 4, "text-anchor": "end" }, svg).textContent = format(v);
  }
  xs.forEach((lab, i) => {
    svgEl("text", { x: x(i), y: height - 10, "text-anchor": "middle" }, svg).textContent = lab;
  });
  for (const s of series) {
    const d = s.values.map((v, i) => `${i ? "L" : "M"}${x(i)},${y(v)}`).join("");
    const path = svgEl("path", { d, fill: "none", "stroke-width": s.bold ? 3 : 2 }, svg);
    path.style.stroke = s.color;
    if (s.dash) path.setAttribute("stroke-dasharray", "5 4");
    s.values.forEach((v, i) => {
      const dot = svgEl("circle", { cx: x(i), cy: y(v), r: 4.5 }, svg);
      dot.style.fill = s.color;
      hover(dot, `<b>${s.name}</b><br>${xs[i]}: ${format(v)}`);
    });
    if (opts.endLabels === false) continue;
    const last = s.values.length - 1;
    const lab = svgEl("text", { x: x(last) + 10, y: y(s.values[last]) + 4 + (s.offset || 0) }, svg);
    lab.textContent = `${s.name} ${format(s.values[last])}`;
    lab.style.fill = s.color;
  }
  return svg;
}

/**
 * points: [{x, y, label, color, note}], opts: {xLabel, yLabel, xLog, xFormat, yFormat, yMin, yMax}
 */
export function scatter(container, points, opts = {}) {
  const width = opts.width || 760, height = opts.height || 340;
  const pad = { l: 52, r: 24, t: 16, b: 44 };
  const xv = (p) => (opts.xLog ? Math.log10(p.x) : p.x);
  const xs = points.map(xv);
  const xMin = Math.min(...xs) - 0.08, xMax = Math.max(...xs) + 0.08;
  const { yMin = 0, yMax = 1, xFormat = (v) => v, yFormat = (v) => v } = opts;
  const X = (v) => pad.l + ((v - xMin) / (xMax - xMin)) * (width - pad.l - pad.r);
  const Y = (v) => pad.t + (1 - (v - yMin) / (yMax - yMin)) * (height - pad.t - pad.b);
  container.replaceChildren();
  const svg = svgEl("svg", { viewBox: `0 0 ${width} ${height}`, class: "chart", role: "img",
    "aria-label": opts.title || "scatter chart" }, container);
  for (let t = 0; t <= 4; t++) {
    const v = yMin + ((yMax - yMin) * t) / 4;
    svgEl("line", { x1: pad.l, x2: width - pad.r, y1: Y(v), y2: Y(v), class: "axis" }, svg);
    svgEl("text", { x: pad.l - 8, y: Y(v) + 4, "text-anchor": "end" }, svg).textContent = yFormat(v);
  }
  for (const tick of opts.xTicks || []) {
    const v = opts.xLog ? Math.log10(tick) : tick;
    svgEl("text", { x: X(v), y: height - 22, "text-anchor": "middle" }, svg).textContent = xFormat(tick);
  }
  svgEl("text", { x: (width + pad.l) / 2, y: height - 4, "text-anchor": "middle" }, svg).textContent = opts.xLabel || "";
  for (const p of points) {
    const g = svgEl("g", {}, svg);
    const c = svgEl("circle", { cx: X(xv(p)), cy: Y(p.y), r: p.big ? 8 : 6 }, g);
    c.style.fill = p.color || "var(--base)";
    c.style.stroke = "var(--card)";
    c.setAttribute("stroke-width", 2);
    if (p.label) {
      const t = svgEl("text", { x: X(xv(p)) + (p.dx ?? 10), y: Y(p.y) + (p.dy ?? 4),
        "text-anchor": p.anchor || "start" }, g);
      t.textContent = p.label;
      if (p.big) t.style.fill = "var(--ink)", t.style.fontWeight = 600;
    }
    if (p.note) hover(g, p.note);
  }
  return svg;
}

export function legend(container, items) {
  container.innerHTML = items
    .map(([name, color]) => `<span><i style="background:${color}"></i>${name}</span>`).join("");
}
