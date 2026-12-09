// RAG metrics page: live retrieval-metric calculator (no data.json numbers needed beyond the nav).
import { boot, segmented } from "./core.js";

const ITEMS = ["orders", "customers", "invoices", "order_lines", "products", "users", "countries", "payments", "stock", "taxes"];
const state = { rel: new Set([0, 3, 6]), k: 5, total: 4 };
const f3 = (v) => v.toFixed(3);

function metrics() {
  const { rel, k, total } = state;
  const top = [...Array(k).keys()];
  const hits = top.filter((i) => rel.has(i));
  const first = [...Array(ITEMS.length).keys()].find((i) => rel.has(i));
  const precAt = hits.map((i, n) => (n + 1) / (i + 1));
  const dcg = hits.reduce((s, i) => s + 1 / Math.log2(i + 2), 0);
  const ideal = [...Array(Math.min(total, k)).keys()].reduce((s, i) => s + 1 / Math.log2(i + 2), 0);
  const pos = hits.map((i) => i + 1).join(", ") || "none";
  return [
    ["Recall@k", hits.length / total, `${hits.length} relevant in the top ${k} / ${total} relevant in total`],
    ["Precision@k", hits.length / k, `${hits.length} relevant / ${k} shown`],
    ["Hit rate@k", hits.length ? 1 : 0, hits.length ? "at least one relevant item in the top k" : "no relevant item in the top k"],
    ["Complete set@k", hits.length >= total ? 1 : 0, `all ${total} relevant items in the top ${k}? ${hits.length >= total ? "yes" : "no"}`],
    ["Reciprocal rank", first === undefined ? 0 : 1 / (first + 1), first === undefined ? "no relevant item" : `first relevant item at position ${first + 1} → 1/${first + 1}`],
    ["Average precision@k", precAt.reduce((a, b) => a + b, 0) / total,
      precAt.length ? `precision at positions ${pos}: ${precAt.map(f3).join(" + ")}, divided by ${total}` : "no relevant item in the top k"],
    ["nDCG@k", ideal ? dcg / ideal : 0, `DCG ${f3(dcg)} (relevant at positions ${pos}) / ideal DCG ${f3(ideal)}`],
  ];
}

function render() {
  const list = document.getElementById("calc-list");
  list.innerHTML = ITEMS.map((name, i) =>
    `<li><button aria-pressed="${state.rel.has(i)}" data-i="${i}"${i >= state.k ? ' class="cut"' : ""}>${name}</button></li>`).join("");
  document.querySelector("#calc-out tbody").innerHTML = metrics().map(([m, v, how]) =>
    `<tr><td>${m}</td><td class="n">${f3(v)}</td><td>${how}</td></tr>`).join("");
}

function calculator() {
  const totalInput = document.getElementById("calc-total");
  document.getElementById("calc-list").addEventListener("click", (e) => {
    const btn = e.target.closest("button");
    if (!btn) return;
    const i = Number(btn.dataset.i);
    state.rel.has(i) ? state.rel.delete(i) : state.rel.add(i);
    state.total = Math.max(state.total, state.rel.size);
    totalInput.value = state.total;
    render();
  });
  totalInput.addEventListener("input", () => {
    state.total = Math.max(Number(totalInput.value) || 1, state.rel.size, 1);
    render();
  });
  segmented(document.getElementById("calc-k"), (v) => { state.k = Number(v); render(); }, "5");
}

boot(() => { calculator(); });
