// Benchmarks page: dataset table, recall at each cut-off, ladder, top-up animation, BEAVER breadth.
import { boot, fmt, segmented, svgEl } from "./core.js";
import { hbars, legend, lines } from "./charts.js";

const NAMES = { spider: "Spider", bird: "BIRD", livesqlbench_large_table: "LiveSQLBench-large", beaver: "BEAVER" };
const ABOUT = {
  spider: "Cross-domain academic text-to-SQL; small, clean schemas.",
  bird: "Larger, dirtier databases with external knowledge hints.",
  livesqlbench_large_table: "Contamination-free, regularly refreshed benchmark; the large-schema variant.",
  beaver: "Real enterprise warehouses (MIT data warehouse, OpenStack Nova/Neutron/Cinder…).",
};
const METHODS = [
  ["hybrid", "Hybrid search", "var(--base)"],
  ["hybrid+bge", "+ bge reranker", "var(--ours)"],
  ["hybrid+llm", "+ LLM reranker, topped up", "var(--signal)"],
];

function datasets(data) {
  const tbody = document.querySelector("#ds-table tbody");
  tbody.innerHTML = Object.entries(NAMES).map(([k, name]) => {
    const s = data.bench.stats[k];
    const hard = k === "beaver" || k === "livesqlbench_large_table";
    return `<tr class="${hard ? "hl" : ""}"><td><b>${name}</b></td><td>${ABOUT[k]}</td>` +
      `<td class="n">${fmt.int(s.tables)}</td><td class="n">${s.databases}</td><td class="n">${s.max_tables_per_db}</td>` +
      `<td class="n">${fmt.int(s.queries)}</td><td class="n">${s.avg_gold_tables.toFixed(1)}</td></tr>`;
  }).join("");
}

function pool(data) {
  legend(document.getElementById("pool-legend"), METHODS.map(([, n, c]) => [n, c]));
  segmented(document.getElementById("pool-ds"), (ds) => {
    const sys = data.bench.system[ds];
    const res = sys.cards;
    const series = METHODS.map(([m, name, color], i) => ({
      name, color, values: res.recall[m], bold: m === "hybrid+llm", offset: [8, 0, -8][i],
    }));
    lines(document.getElementById("pool-chart"), series, ["top 10", "top 20", "top 30", "top 40"],
      { min: 0.6, max: 1, format: fmt.pct0, title: "Recall at each cut-off", endLabels: false, height: 280 });
    const r = res.recall, h = r.hybrid, l = r["hybrid+llm"], b = r["hybrid+bge"];
    const pts = (a, c) => Math.round((a - c) * 100);
    document.getElementById("pool-note").innerHTML =
      `<b>${NAMES[ds]}</b> (${sys.sample} questions, blind cards). Step 1, search: the top 40 hold ${fmt.pct0(h[3])} of the needed tables. ` +
      `Step 2, cut to 10 in search order: ${fmt.pct0(h[0])} remain, so <b>${pts(h[3], h[0])} points are lost at the cut</b>, ` +
      `against ${pts(1, h[3])} points lost in step 1 (search). Reordering the 40 before the cut shrinks the loss: ` +
      `bge reranker keeps ${fmt.pct0(b[0])} (${pts(h[3], b[0])} points lost), LLM reranker with top-up keeps ${fmt.pct0(l[0])} (${pts(h[3], l[0])} points lost). ` +
      `The LLM itself keeps ${res.kept.toFixed(1)} tables per question; the top-up fills the rest.`;
  });
}

function joins(data) {
  const res = data.bench.system.livesqlbench_large_table.cards;
  document.querySelector("#joins-table tbody").innerHTML = METHODS.map(([m, name]) => {
    const top = res.recall[m][0], j = res.joins[m], c = res.joins_control[m];
    const gain = Math.round((j - c) * 1000) / 10;
    return `<tr${gain > 0 ? ' class="hl"' : ""}><td>${name}</td><td class="n">${fmt.pct1(top)}</td><td class="n">${fmt.pct1(j)}</td>` +
      `<td class="n">${fmt.pct1(c)}</td><td class="n">${gain > 0 ? "+" : ""}${gain.toFixed(1)} pts</td><td class="n">${res.joins_added[m].toFixed(2)}</td></tr>`;
  }).join("");
}

function ladder(data) {
  const steps = (ds) => {
    const b = data.bench, sys = b.system[ds].cards;
    const rows = [
      { label: "Bare documents, hybrid", value: b.bare[ds].hybrid, color: "var(--base)" },
      { label: "Blind cards, hybrid", value: b.cards[ds].hybrid, color: "var(--ours)" },
      { label: "Cards + bge reranker *", value: sys.recall["hybrid+bge"][0], color: "var(--ours)" },
    ];
    if (ds === "livesqlbench_large_table") {
      rows.push({ label: "Cards + bge + FK join graph *", value: sys.joins["hybrid+bge"], color: "var(--ours)",
        note: "Adds the tables on foreign-key paths between the top 5 (beyond the top 10)." });
    }
    rows.push({ label: "Cards + LLM, topped up *", value: sys.recall["hybrid+llm"][0], color: "var(--signal)", highlight: true });
    rows.push({ label: "Cards + LLM, top 20 *", value: sys.recall["hybrid+llm"][1], color: "var(--signal)" });
    return rows;
  };
  segmented(document.getElementById("ladder-ds"), (ds) =>
    hbars(document.getElementById("ladder-chart"), steps(ds), { max: 1, format: fmt.pct1, title: "Recall at 10" }));
}

function breadth(data) {
  const rows = data.bench.beaver_breadth.map((r) => ({
    label: `${r.gold_tables} tables (${r.questions} q)`, value: r.recall10,
    color: r.recall10 < 0.5 ? "var(--signal)" : "var(--ours)",
  }));
  hbars(document.getElementById("breadth-chart"), rows, { max: 1, format: fmt.pct0, labelWidth: 200 });
}

// Illustration of the top-up (not benchmark data).
const HYBRID = ["order_archive", "orders", "customers_v2", "customers", "order_lines"];
const PICKS = ["orders", "customers"];
const NEEDED = new Set(["orders", "customers", "order_lines"]);

function topup() {
  const host = document.getElementById("topup-svg");
  const svg = svgEl("svg", { viewBox: "0 0 900 300", class: "diagram", role: "img", "aria-label": "Top-up illustration" }, host);
  const cols = [["Hybrid order", 20], ["LLM picks", 330], ["Topped up to 5", 640]];
  cols.forEach(([t, x]) => {
    const h = svgEl("text", { x, y: 20, "font-size": 14, "font-weight": 600 }, svg);
    h.textContent = t;
  });
  const slot = (x, i, name, cls, delay) => {
    const g = svgEl("g", {}, svg);
    g.style.opacity = delay == null ? 1 : 0;
    g.style.transition = "opacity .35s";
    svgEl("rect", { x, y: 34 + i * 48, width: 240, height: 38, rx: 7, class: `box ${NEEDED.has(name) ? "signal" : ""}` }, g);
    svgEl("text", { x: x + 14, y: 58 + i * 48, "font-size": 13, "font-family": "ui-monospace, Menlo, monospace" }, g).textContent = name;
    if (cls) svgEl("text", { x: x + 226, y: 58 + i * 48, "font-size": 11, "text-anchor": "end", class: "muted" }, g).textContent = cls;
    if (delay != null) setTimeout(() => (g.style.opacity = 1), delay);
    return g;
  };
  const draw = (animate) => {
    svg.querySelectorAll("g").forEach((g) => g.remove());
    HYBRID.forEach((n, i) => slot(20, i, n, `#${i + 1}`));
    PICKS.forEach((n, i) => slot(330, i, n, "LLM", animate ? 300 + i * 300 : null));
    const filled = [...PICKS, ...HYBRID.filter((n) => !PICKS.includes(n))].slice(0, 5);
    filled.forEach((n, i) => slot(640, i, n, i < PICKS.length ? "LLM" : `hybrid #${HYBRID.indexOf(n) + 1}`,
      animate ? 1100 + i * 350 : null));
  };
  draw(false);
  document.getElementById("topup-play").addEventListener("click", () => draw(true));
}

boot((data) => {
  datasets(data);
  pool(data);
  ladder(data);
  joins(data);
  breadth(data);
  topup();
});
