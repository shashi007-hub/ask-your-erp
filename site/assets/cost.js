// Cost page: per-step cost per 100 questions, price details, BEAVER calculator. Money follows the ₹/€ toggle.
import { boot, fmt, segmented } from "./core.js";
import { hbars, legend } from "./charts.js";

const STEP_NAMES = { rerank_llm: "Pick the tables", generate_sql: "Write the SQL", summarize: "Explain the answer" };
const ORDER = ["rerank_llm", "generate_sql", "summarize"];
const CUTS = ["top10", "top20", "top30", "top40", "all"];
const CUT_LABEL = { top10: "10 tables", top20: "20 tables", top30: "30 tables", top40: "40 tables", all: "all tables" };

function steps(data) {
  const byStep = Object.fromEntries(data.cost.app_steps.map((s) => [s.step, s]));
  const list = ORDER.map((k) => byStep[k]).filter(Boolean);
  hbars(document.getElementById("step-chart"), list.map((s) => ({
    label: STEP_NAMES[s.step], value: s.inr * 100, color: "var(--ours)",
    note: `${s.calls} calls measured · typical ${fmt.sec(s.p50_ms)}`,
  })), { format: fmt.money, title: "Cost per 100 questions by step", labelWidth: 200 });
  const p = data.cost.prices;
  document.querySelector("#price-table tbody").innerHTML = list.map((s) => {
    const model = p.roles[s.step], m = p.per_million_inr[model];
    return `<tr><td>${STEP_NAMES[s.step]}</td><td><code>${model}</code></td><td class="n">${fmt.money(m.input)}</td>` +
      `<td class="n">${fmt.money(m.cached_input)}</td><td class="n">${fmt.money(m.output)}</td></tr>`;
  }).join("");
  document.querySelector("#step-table tbody").innerHTML = list.map((s) =>
    `<tr><td>${STEP_NAMES[s.step]}</td><td class="n">${s.calls}</td><td class="n">${fmt.int(s.prompt_tokens)}</td>` +
    `<td class="n">${fmt.int(s.cached_tokens)}</td><td class="n">${fmt.int(s.completion_tokens)}</td><td class="n">${fmt.sec(s.p50_ms)}</td></tr>`).join("");
}

/** One BEAVER option, per question, in ₹: picker (optional) + SQL writer + summary. */
function option(data, cut, picker) {
  const c = data.cost, prompt = c.beaver_prompt;
  const summary = c.app_steps.find((s) => s.step === "summarize").inr;
  const rr = picker && cut !== "all" ? c.beaver_rerank.inr : 0;
  const recall = rr ? data.bench.system.beaver.cards.recall["hybrid+llm"][CUTS.indexOf(cut)] : prompt[`${cut}:recall`];
  return { inr: rr + prompt[`${cut}:columns:inr`] + summary, recall, tokens: prompt[`${cut}:columns:prompt_tokens`] };
}

function calculator(data) {
  const state = { cut: "top10", picker: false };
  const render = () => {
    const o = option(data, state.cut, state.picker);
    document.getElementById("o-recall").textContent = fmt.pct0(o.recall);
    document.getElementById("o-cost").textContent = fmt.money100(o.inr);
    document.getElementById("o-tokens").textContent = fmt.int(o.tokens);
    const rows = [];
    for (const picker of [false, true]) {
      for (const cut of CUTS) {
        if (picker && cut === "all") continue;
        const x = option(data, cut, picker);
        rows.push({
          label: `${CUT_LABEL[cut]}${picker ? " + picker" : ""} · found ${fmt.pct0(x.recall)}`,
          value: x.inr * 100, highlight: cut === state.cut && picker === state.picker,
          color: picker ? "var(--signal)" : "var(--ours)",
        });
      }
    }
    hbars(document.getElementById("calc-chart"), rows, { format: fmt.money, labelWidth: 290, title: "Cost per 100 questions" });
  };
  segmented(document.getElementById("c-k"), (v) => { state.cut = v; render(); });
  segmented(document.getElementById("c-rr"), (v) => { state.picker = v === "llm"; render(); });
  legend(document.getElementById("calc-legend"), [["search only", "var(--ours)"], ["with the picker step", "var(--signal)"]]);
  return render;
}

boot((data) => {
  steps(data);
  const redraw = calculator(data);
  return () => { steps(data); redraw(); };
});
