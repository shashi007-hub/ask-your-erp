// Clickable SVG diagram of the question pipeline (the schema diagram is in schema.js).
import { svgEl } from "./core.js";

function wire(svg, groups, onPick) {
  const pick = (g, i) => { groups.forEach((o) => o.classList.toggle("on", o === g)); onPick(i); };
  groups.forEach((g, i) => {
    g.addEventListener("click", () => pick(g, i));
    g.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); pick(g, i); } });
  });
}

const STEPS = [
  ["Question", "plain English", "", "Untrusted text. Embedded locally (bge-m3) and tokenised for keyword search."],
  ["Hybrid search", "vector + BM25 → 40", "ours", "Over 544 cards (522 tables, 14 business rules, 8 worked examples). Reciprocal rank fusion of the two rankings. ₹0, ~0.3 s."],
  ["LLM reranker", "40 → a few tables", "ours", "glm5.3-flash reads the 40 card descriptions and returns only the tables the question needs (3–4 on the external benchmarks; joins, rules and examples bring the Odoo prompt to ~8 tables). ~₹0.025, ~1 s."],
  ["Context", "rules · examples", "ours", "Join conditions between kept tables, matching glossary rules and verified example SQL are added after the schema."],
  ["SQL writer", "one SELECT", "", "deepseek-v4.1-flash writes one query over only the shown tables, or replies CANNOT_ANSWER. On an error it retries with the message (escalating to glm5.3 on the 2nd retry)."],
  ["Validator", "allow-list", "signal", "sqlglot parse: exactly one SELECT/WITH, no DDL/DML, no dangerous functions, only tables that were shown. Rejects otherwise."],
  ["Read-only run", "erp_reader role", "signal", "Runs as a PostgreSQL role that can only SELECT, with a timeout and a row cap. Generated SQL can never write."],
  ["Answer", "rows + SQL + tables", "", "A short summary (glm5.3-flash), the rows, the SQL and the tables used, streamed to the UI."],
];
const OFFLINE = [
  ["Introspect", "tables, columns, FKs"], ["Describe", "LLM card per table"], ["Index", "vectors + tsvector"],
];

export function pipelineDiagram(container, detail) {
  container.replaceChildren();
  const svg = svgEl("svg", { viewBox: "0 0 1030 250", class: "diagram", role: "img", "aria-label": "Question pipeline" }, container);
  const gap = 128, groups = [];
  const m = svgEl("marker", { id: "arr2", viewBox: "0 0 10 10", refX: 9, refY: 5, markerWidth: 7, markerHeight: 7, orient: "auto" },
    svgEl("defs", {}, svg));
  svgEl("path", { d: "M0,0 L10,5 L0,10 z", class: "muted" }, m);
  STEPS.forEach(([title, sub, cls], i) => {
    const x = 4 + i * gap;
    if (i) svgEl("line", { x1: x - gap + 118, y1: 51, x2: x, y2: 51, class: "edge" }, svg);
    const g = svgEl("g", { class: "click", tabindex: 0, role: "button" }, svg);
    svgEl("rect", { x, y: 26, width: 118, height: 52, rx: 8, class: `box ${cls}` }, g);
    svgEl("text", { x: x + 59, y: 47, "text-anchor": "middle", "font-size": 13, "font-weight": 600 }, g).textContent = title;
    svgEl("text", { x: x + 59, y: 65, "text-anchor": "middle", "font-size": 11, class: "muted" }, g).textContent = sub;
    groups.push(g);
  });
  svgEl("text", { x: 4, y: 14, "font-size": 11, class: "muted" }, svg).textContent = "ONLINE · per question";
  svgEl("text", { x: 4, y: 150, "font-size": 11, class: "muted" }, svg).textContent = "OFFLINE · once per schema change";
  OFFLINE.forEach(([title, sub], i) => {
    const x = 4 + i * 150;
    if (i) svgEl("line", { x1: x - 18, y1: 190, x2: x, y2: 190, class: "edge" }, svg);
    svgEl("rect", { x, y: 164, width: 132, height: 52, rx: 8, class: "box" }, svg);
    svgEl("text", { x: x + 66, y: 186, "text-anchor": "middle", "font-size": 13, "font-weight": 600 }, svg).textContent = title;
    svgEl("text", { x: x + 66, y: 204, "text-anchor": "middle", "font-size": 11, class: "muted" }, svg).textContent = sub;
  });
  svgEl("path", { d: `M ${4 + 2 * 150 + 66},164 C ${4 + 2 * 150 + 66},120 ${4 + gap + 59},124 ${4 + gap + 59},80`, class: "edge", "stroke-dasharray": "4 4", "marker-end": "url(#arr2)" }, svg);
  svgEl("text", { x: 450, y: 194, "font-size": 12, class: "muted" }, svg).textContent = "544 schema cards (522 tables + 14 rules + 8 examples) feed the search";
  wire(svg, groups, (i) => {
    const [title, , , text] = STEPS[i];
    detail.innerHTML = `<h3>${title}</h3><p>${text}</p>`;
  });
}
