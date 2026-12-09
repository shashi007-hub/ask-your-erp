// Story page: table haystack, phase stepper, failure classes, traced question.
import { boot, fmt, hover, svgEl } from "./core.js";
import { hbars } from "./charts.js";
import { pipelineDiagram } from "./diagrams.js";
import { schemaDiagram } from "./schema.js";

const COLS = 46, CELL = 18, GAP = 3;
const HAY_LABELS = { q01: "Count orders", q04: "Top products", q05: "Orders per salesperson",
  q10: "Sales by country", q71: "Stock by warehouse", q74: "Low stock", q84: "Debit by account type" };

function haystack(data) {
  const tables = data.own_erp.table_map;
  const host = document.getElementById("haystack");
  const rows = Math.ceil(tables.length / COLS);
  const svg = svgEl("svg", { viewBox: `0 0 ${COLS * (CELL + GAP)} ${rows * (CELL + GAP)}`, class: "chart",
    role: "img", "aria-label": `${tables.length} Odoo tables` }, host);
  const maxCols = Math.max(...tables.map(([, c]) => c));
  const cells = new Map();
  tables.forEach(([name, cols], i) => {
    const r = svgEl("rect", { x: (i % COLS) * (CELL + GAP), y: Math.floor(i / COLS) * (CELL + GAP),
      width: CELL, height: CELL, rx: 4 }, svg);
    r.style.fill = "var(--base)";
    r.style.opacity = 0.25 + 0.55 * Math.sqrt(cols / maxCols);
    r.style.transition = "fill .3s, opacity .3s";
    hover(r, `<code>${name}</code><br>${cols} columns`);
    cells.set(name, r);
  });
  const seg = document.getElementById("hay-q");
  const text = document.getElementById("hay-text");
  for (const q of data.own_erp.haystack) {
    const b = Object.assign(document.createElement("button"), { value: q.id, textContent: HAY_LABELS[q.id] || q.id });
    b.title = q.question;
    seg.appendChild(b);
  }
  const show = (id) => {
    const q = data.own_erp.haystack.find((x) => x.id === id);
    for (const [name, r] of cells) {
      const hit = q.gold_tables.includes(name);
      r.style.fill = hit ? "var(--signal)" : "var(--base)";
      r.style.opacity = hit ? 1 : 0.32;
    }
    text.innerHTML = `“${q.question}” needs <b>${q.gold_tables.length} of ${tables.length}</b> tables: ` +
      q.gold_tables.map((t) => `<code>${t}</code>`).join(", ");
  };
  seg.querySelectorAll("button").forEach((b) => b.addEventListener("click", () => {
    seg.querySelectorAll("button").forEach((o) => o.setAttribute("aria-pressed", String(o === b)));
    show(b.value);
  }));
  seg.querySelector('button[value="q04"]')?.click();
}

// Bars shown under the phase stepper; `p` = the phase that introduced the row.
const PHASE_ROWS = [
  { k: "dev.full_schema", label: "Whole schema (522 tables)", p: 0 },
  { k: "dev.dense_names", label: "Search table names", p: 0 },
  { k: "dev.dense_cards", label: "Search schema cards", p: 1 },
  { k: "dev.hybrid", label: "+ keyword search (hybrid)", p: 1 },
  { k: "dev.hybrid_rerank", label: "+ bge reranker", p: 2 },
  { k: "dev.hybrid_llmrerank", label: "LLM reranker instead", p: 2 },
  { k: "dev.joins", label: "+ join paths", p: 3 },
  { k: "dev.rules", label: "+ business rules", p: 3 },
  { k: "dev.examples", label: "+ worked examples", p: 3 },
  { k: "dev.full_llmrerank", label: "App pipeline", p: 3 },
  { k: "dev_v2.full_llmrerank", label: "App + prompt v2 (dev)", p: 4 },
  { k: "test.full_llmrerank", label: "App, unseen test split", p: 4 },
  { k: "test.full_schema", label: "Whole schema, unseen test", p: 4 },
];

function phaseRows(data, phase) {
  return PHASE_ROWS.filter((r) => r.p <= phase).map((r) => {
    const [set, cfg] = r.k.split(".");
    const s = data.own_erp[set][cfg];
    const isBase = cfg === "full_schema";
    return {
      label: r.label, value: s.ex, highlight: r.p === phase,
      color: isBase ? "var(--base)" : r.p === phase ? "var(--signal)" : "var(--ours)",
      note: `<b>${r.label}</b><br>accuracy ${fmt.pct1(s.ex)} ± ${fmt.pct1(s.ex_std)}<br>` +
        (s.recall_5 != null ? `recall@5 ${fmt.pct1(s.recall_5)}<br>` : "") +
        `${fmt.int(s.context_tokens)} prompt tokens · ${fmt.money100(s.cost_inr_per_q)} / 100 questions`,
    };
  });
}

function phases(data) {
  const buttons = [...document.querySelectorAll("#phase-list button")];
  const bodies = [...document.querySelectorAll(".phase-body")];
  const chart = document.getElementById("phase-chart");
  const select = (p) => {
    buttons.forEach((b) => b.setAttribute("aria-selected", String(+b.dataset.p === p)));
    bodies.forEach((b) => (b.hidden = +b.dataset.phase !== p));
    hbars(chart, phaseRows(data, p), { max: 1, format: fmt.pct1, title: "Answer accuracy by pipeline", labelWidth: 220 });
  };
  buttons.forEach((b) => b.addEventListener("click", () => select(+b.dataset.p)));
  select(0);
  return () => select(+(buttons.find((b) => b.getAttribute("aria-selected") === "true")?.dataset.p ?? 0));
}

function failures(data) {
  document.querySelector("#fail-table tbody").innerHTML = data.own_erp.failures.map((f) =>
    `<tr${f.retrieval ? ' class="hl"' : ""}><td><b>${f.cause}</b></td><td class="n">${f.n}</td><td>${f.example}</td>` +
    `<td>${f.detail}</td><td class="n">${f.also_full_schema} of ${f.n}</td></tr>`).join("");
}

function trace(data) {
  const t = data.own_erp.trace;
  document.getElementById("trace-tables").innerHTML = t.gold_tables.map((x) => `<code>${x}</code>`).join(", ");
  document.getElementById("trace-sql").textContent = t.sql
    .replace(/ (FROM|JOIN|WHERE|GROUP BY|ORDER BY|LIMIT) /g, "\n$1 ");
}

boot((data) => {
  haystack(data);
  schemaDiagram(document.getElementById("schema-svg"), document.getElementById("schema-detail"),
    document.getElementById("schema-q"), data);
  pipelineDiagram(document.getElementById("pipeline-svg"), document.getElementById("pipeline-detail"));
  const refreshPhases = phases(data);
  failures(data);
  trace(data);
  return refreshPhases;
});
