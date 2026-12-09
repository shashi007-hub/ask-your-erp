// Shared helpers: load data.json, format numbers, fill [data-v] slots, tooltips.
// Every number on the site comes from data.json (built from eval/results by make site).

// Currency: ₹ (stored) or € (display only, rate from config/pricing.yaml). Remembered per browser.
export const money = { cur: localStorage.getItem("cur") === "EUR" ? "EUR" : "INR", rate: 100 };
function moneyFmt(inr) {
  const v = money.cur === "EUR" ? inr / money.rate : inr;
  const sym = money.cur === "EUR" ? "€" : "₹";
  const digits = v === 0 ? 0 : v < 0.1 ? 4 : v < 10 ? 2 : 0;
  return `${sym}${v.toLocaleString("en-IN", { minimumFractionDigits: digits, maximumFractionDigits: digits })}`;
}

export const fmt = {
  money: moneyFmt,
  money100: (inr) => moneyFmt(inr * 100),
  pct0: (v) => `${Math.round(v * 100)}%`,
  pct1: (v) => `${(v * 100).toFixed(1)}%`,
  r2: (v) => v.toFixed(2),
  inr2: (v) => `₹${v.toFixed(2)}`,
  inr3: (v) => `₹${v.toFixed(3)}`,
  inr4: (v) => `₹${v.toFixed(4)}`,
  int: (v) => Math.round(v).toLocaleString("en-IN"),
  sec: (v) => `${(v / 1000).toFixed(1)} s`,
  date: (v) => String(v).slice(0, 10),
  raw: (v) => String(v),
};

export function get(obj, path) {
  return path.split(".").reduce((o, k) => (o == null ? undefined : o[k]), obj);
}

export async function loadData() {
  const res = await fetch(new URL("../data.json", import.meta.url));
  if (!res.ok) throw new Error(`data.json: ${res.status}`);
  return res.json();
}

/** Fill <x data-v="path" data-f="format"> with values from data. */
export function bind(data, root = document) {
  for (const el of root.querySelectorAll("[data-v]")) {
    const v = get(data, el.dataset.v);
    if (v === undefined) { el.textContent = "?"; console.warn("missing", el.dataset.v); continue; }
    el.textContent = (fmt[el.dataset.f || "raw"] || fmt.raw)(v);
  }
}

let tipEl;
export function tip(html, evt) {
  tipEl ??= Object.assign(document.body.appendChild(document.createElement("div")), { className: "tip" });
  if (!html) { tipEl.style.opacity = 0; return; }
  tipEl.innerHTML = html;
  const x = Math.min(evt.clientX + 14, innerWidth - tipEl.offsetWidth - 8);
  tipEl.style.left = `${x}px`;
  tipEl.style.top = `${evt.clientY + 14}px`;
  tipEl.style.opacity = 1;
}

/** Attach a hover tooltip to an element. */
export function hover(el, html) {
  el.addEventListener("mousemove", (e) => tip(typeof html === "function" ? html() : html, e));
  el.addEventListener("mouseleave", () => tip(null));
}

/** render(data) builds the page once and may return a refresh() for currency changes. */
/** Segmented buttons: <div class="seg" data-group="x"><button value="a">…</button></div>. */
export function segmented(container, onChange, initial) {
  const buttons = [...container.querySelectorAll("button")];
  if (initial) buttons.forEach((b) => b.setAttribute("aria-pressed", String(b.value === initial)));
  const select = (btn) => {
    buttons.forEach((b) => b.setAttribute("aria-pressed", String(b === btn)));
    onChange(btn.value);
  };
  buttons.forEach((b) => b.addEventListener("click", () => select(b)));
  select(buttons.find((b) => b.getAttribute("aria-pressed") === "true") || buttons[0]);
}

export const SVG_NS = "http://www.w3.org/2000/svg";
export function svgEl(tag, attrs = {}, parent) {
  const el = document.createElementNS(SVG_NS, tag);
  for (const [k, v] of Object.entries(attrs)) el.setAttribute(k, v);
  if (parent) parent.appendChild(el);
  return el;
}

export function cssVar(name) {
  return getComputedStyle(document.documentElement).getPropertyValue(name).trim();
}

export function markNav() {
  const here = location.pathname.split("/").pop() || "index.html";
  for (const a of document.querySelectorAll(".nav a.link")) {
    if (a.getAttribute("href") === here) a.setAttribute("aria-current", "page");
  }
}

function currencyToggle(rerender) {
  const nav = document.querySelector(".nav .wrap");
  const seg = Object.assign(document.createElement("div"), { className: "seg cur", title: "Currency" });
  seg.innerHTML = '<button value="INR">₹</button><button value="EUR">€</button>';
  nav.appendChild(seg);
  segmented(seg, (v) => {
    if (v === money.cur && seg.dataset.ready) return;
    money.cur = v;
    localStorage.setItem("cur", v);
    seg.dataset.ready = "1";
    rerender();
  }, money.cur);
}

export async function boot(render) {
  markNav();
  try {
    const data = await loadData();
    money.rate = data.cost.prices.eur.inr_per_unit;
    let refresh = null;
    currencyToggle(() => {
      bind(data);
      if (refresh === null) refresh = render(data) || (() => {});  // first call: build the page once
      else refresh();                                               // later: currency changed
    });
  } catch (err) {
    console.error(err);
    document.body.insertAdjacentHTML("afterbegin",
      `<p class="wrap note">Could not load data.json (${err.message}). Serve the folder over HTTP: ` +
      `<code>python3 -m http.server -d site</code>.</p>`);
  }
}
