// Schema diagram: 16 core Odoo tables, their foreign keys, and the join path of a chosen question.
import { svgEl } from "./core.js";

const W = 176, H = 46;

// name: [x, y, what can go wrong with this table]
const TABLES = {
  res_users: [20, 20, "A salesperson is a user. The person's name is not here: follow res_users.partner_id to res_partner."],
  res_partner: [330, 20, "Customers, vendors, contacts and companies all live in this one table. customer_rank and supplier_rank tell them apart."],
  res_country: [640, 20, "Reached through res_partner.country_id. “Sales per country” therefore needs three tables."],
  sale_order: [20, 145, "Quotations and confirmed orders share this table; confirmed = state 'sale'. It has two totals, amount_untaxed and amount_total."],
  purchase_order: [228, 145, "Same shape as sales; confirmed = state 'purchase' or 'done'."],
  stock_picking: [640, 145, "One transfer (a receipt or a delivery). Its product movements are in stock_move."],
  account_move: [850, 145, "Invoices, vendor bills and journal entries are all rows here, told apart by move_type. Posted = state 'posted'."],
  sale_order_line: [20, 270, "One row per product on an order. Summing header totals after joining lines counts each order once per line (fan-out)."],
  purchase_order_line: [228, 270, "What was actually bought. Vendor price lists (product_supplierinfo) are a different thing."],
  stock_move: [640, 270, "One product movement between two locations."],
  account_move_line: [850, 270, "Debit, credit and balance per account. balance = debit − credit, so it sums to ~0 per entry."],
  product_product: [330, 395, "The product variant. Order, purchase and stock lines point here, but the name is not here."],
  stock_quant: [640, 395, "Quantity on hand per product and location."],
  account_account: [850, 395, "The chart of accounts, including the account type."],
  product_template: [330, 510, "The product's name, stored as JSON: name->>'en_US'."],
  stock_location: [640, 510, "Warehouse locations. usage = 'internal' marks the ones that count as stock on hand."],
};
// [child table, foreign-key column, parent table]
const LINKS = [
  ["res_users", "partner_id", "res_partner"], ["res_partner", "country_id", "res_country"],
  ["sale_order", "partner_id", "res_partner"], ["purchase_order", "partner_id", "res_partner"],
  ["stock_picking", "partner_id", "res_partner"], ["account_move", "partner_id", "res_partner"],
  ["sale_order", "user_id", "res_users"], ["sale_order_line", "order_id", "sale_order"],
  ["purchase_order_line", "order_id", "purchase_order"], ["stock_move", "picking_id", "stock_picking"],
  ["account_move_line", "move_id", "account_move"], ["sale_order_line", "product_id", "product_product"],
  ["purchase_order_line", "product_id", "product_product"], ["stock_move", "product_id", "product_product"],
  ["stock_quant", "product_id", "product_product"], ["product_product", "product_tmpl_id", "product_template"],
  ["stock_quant", "location_id", "stock_location"], ["stock_move", "location_id", "stock_location"],
  ["account_move_line", "account_id", "account_account"],
];
const SHORT = { q04: "Top 5 products by revenue", q05: "Orders per salesperson", q10: "Sales per country",
  q74: "Products under 20 units", q84: "Debit per account type" };
// How the gold SQL of each example question walks the diagram.
const WALKS = {
  q04: ["Start at <code>sale_order_line</code>: one row per product sold, with <code>price_subtotal</code>.",
    "Follow <code>order_id</code> to <code>sale_order</code> and keep confirmed orders: <code>state = 'sale'</code>.",
    "Follow <code>product_id</code> to <code>product_product</code>, then <code>product_tmpl_id</code> to <code>product_template</code>, where the name is.",
    "Group by product name, sum, take the top 5."],
  q05: ["Start at <code>sale_order</code>. Its <code>user_id</code> is the salesperson.",
    "<code>res_users</code> holds the login, not the name: follow <code>partner_id</code> to <code>res_partner</code>.",
    "Count orders per name. No state filter: the question says “sales orders”, not “confirmed”. The app added one anyway, and this was its most common error."],
  q10: ["Start at <code>sale_order</code>, confirmed only.",
    "Follow <code>partner_id</code> to the customer in <code>res_partner</code>, then <code>country_id</code> to <code>res_country</code>.",
    "Sum per country. The trap: <code>amount_total</code> or <code>amount_untaxed</code>? The question says “total”; the app picked untaxed."],
  q74: ["Start at <code>stock_quant</code>: quantity per product and location.",
    "Follow <code>location_id</code> to <code>stock_location</code> and keep <code>usage = 'internal'</code>.",
    "Follow <code>product_id</code> → <code>product_product</code> → <code>product_template</code> for the name; keep totals between 0 and 20."],
  q84: ["Start at <code>account_move_line</code>: the debit amounts.",
    "Follow <code>move_id</code> to <code>account_move</code> and keep <code>state = 'posted'</code>.",
    "Follow <code>account_id</code> to <code>account_account</code> for the account type. Retrieval missed this table, so the app refused: a retrieval failure."],
};

function anchor([x, y], [tx, ty]) {
  const cx = x + W / 2, cy = y + H / 2, dx = tx + W / 2 - cx, dy = ty + H / 2 - cy;
  const s = Math.min(Math.abs(W / 2 / (dx || 1e-9)), Math.abs(H / 2 / (dy || 1e-9)));
  return [cx + dx * s, cy + dy * s];
}

function draw(svg, counts) {
  const defs = svgEl("defs", {}, svg);
  for (const [id, cls] of [["fk", "muted"], ["fk-on", ""]]) {
    const m = svgEl("marker", { id, viewBox: "0 0 10 10", refX: 9, refY: 5, markerWidth: 7, markerHeight: 7, orient: "auto" }, defs);
    const p = svgEl("path", { d: "M0,0 L10,5 L0,10 z", class: cls }, m);
    if (id === "fk-on") p.style.fill = "var(--signal)";
  }
  const edges = LINKS.map(([a, col, b]) => {
    const [x1, y1] = anchor(TABLES[a], TABLES[b]), [x2, y2] = anchor(TABLES[b], TABLES[a]);
    const g = svgEl("g", {}, svg);
    const line = svgEl("line", { x1, y1, x2, y2, class: "edge", "marker-end": "url(#fk)" }, g);
    const label = svgEl("text", { x: (x1 + x2) / 2 + 4, y: (y1 + y2) / 2 - 4, "font-size": 12,
      "font-family": "ui-monospace, Menlo, monospace" }, g);
    label.textContent = col;
    label.style.fill = "var(--signal)";
    label.style.opacity = 0;
    return { a, b, line, label };
  });
  const boxes = Object.entries(TABLES).map(([name, [x, y]]) => {
    const g = svgEl("g", { class: "click", tabindex: 0, role: "button", "aria-label": name }, svg);
    const rect = svgEl("rect", { x, y, width: W, height: H, rx: 8, class: "box" }, g);
    svgEl("text", { x: x + W / 2, y: y + 20, "text-anchor": "middle", "font-size": 14,
      "font-family": "ui-monospace, Menlo, monospace" }, g).textContent = name;
    const n = counts[name] || 0;
    svgEl("text", { x: x + W / 2, y: y + 37, "text-anchor": "middle", "font-size": 11, class: "muted" }, g)
      .textContent = `used by ${n} question${n === 1 ? "" : "s"}`;
    return { name, g, rect };
  });
  return { edges, boxes };
}

export function schemaDiagram(container, detail, picker, data) {
  container.replaceChildren();
  const svg = svgEl("svg", { viewBox: "0 0 1046 570", class: "diagram", role: "img",
    "aria-label": "Core Odoo tables and their foreign keys" }, container);
  const counts = data.own_erp.gold_counts;
  const { edges, boxes } = draw(svg, counts);
  const total = Object.values(counts).reduce((x, y) => x + y, 0);
  const here = Object.keys(TABLES).reduce((x, t) => x + (counts[t] || 0), 0);
  const cov = document.getElementById("schema-coverage");
  if (cov) cov.textContent = `${Math.round((100 * here) / total)}% of all table uses in the gold SQL`;
  const questions = data.own_erp.haystack.filter((q) => WALKS[q.id]);
  const show = (q) => {
    const on = new Set(q.gold_tables);
    for (const b of boxes) b.rect.setAttribute("class", `box ${on.has(b.name) ? "signal" : ""}`);
    for (const e of edges) {
      const hit = on.has(e.a) && on.has(e.b);
      e.line.style.stroke = hit ? "var(--signal)" : "";
      e.line.setAttribute("stroke-width", hit ? 2.6 : 1.4);
      e.line.setAttribute("marker-end", hit ? "url(#fk-on)" : "url(#fk)");
      e.label.style.opacity = hit ? 1 : 0;
    }
    detail.innerHTML = `<h3>${q.question}</h3><ol>${WALKS[q.id].map((s) => `<li>${s}</li>`).join("")}</ol>`;
  };
  picker.replaceChildren(...questions.map((q) => Object.assign(document.createElement("button"),
    { value: q.id, textContent: SHORT[q.id] || q.id, title: q.question })));
  picker.querySelectorAll("button").forEach((btn) => btn.addEventListener("click", () => {
    picker.querySelectorAll("button").forEach((o) => o.setAttribute("aria-pressed", String(o === btn)));
    show(questions.find((q) => q.id === btn.value));
  }));
  for (const b of boxes) {
    const open = () => { detail.innerHTML = `<h3><code>${b.name}</code></h3><p>${TABLES[b.name][2]}</p>`; };
    b.g.addEventListener("click", open);
    b.g.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); open(); } });
  }
  picker.querySelector('button[value="q04"]')?.click();
}
