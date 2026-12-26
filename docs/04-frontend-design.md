# 04 — Frontend design (Angular)

Latest stable Angular (check `ng version` at P0), standalone components, signals, new control flow
(`@if`, `@for`), zoneless change detection if the CLI default supports it.
**No Angular Material, Bootstrap, PrimeNG or other corporate component kits.**

## 1. Stack

| Concern | Choice |
| --- | --- |
| Styling | Tailwind CSS v4 + CSS variables for design tokens |
| Accessible primitives | Angular CDK only (overlay, dialog, a11y/focus trap, listbox, virtual scroll) |
| Icons | `lucide-angular` |
| Font | Geist Sans + Geist Mono (or Inter + JetBrains Mono), self-hosted |
| SQL highlighting | `shiki` (lazy-loaded) or a small highlight.js SQL bundle |
| Charts (spend page) | Hand-rolled SVG components (bar, sparkline, meter) — no chart library |
| API client | Generated from `docs/openapi.yaml` with `openapi-typescript` + a thin typed fetch/HttpClient wrapper |
| State | Signals in feature stores (`*.store.ts`); no NgRx |
| Tests | CLI default unit runner (Vitest in recent Angular) + Playwright e2e |

## 2. Look and feel ("modern, not corporate")

- Neutral zinc greys, **one** accent (violet `#7c3aed` / dark `#a78bfa`); light and dark themes via `data-theme`.
- Generous spacing, `rounded-2xl` cards, 1px hairline borders, no heavy shadows; subtle glass on the top bar only.
- Command-bar style question input centred on the Ask page; `⌘K` / `Ctrl K` focuses it from anywhere.
- Streaming pipeline shown as animated step chips: *Finding tables → Connecting → Writing SQL → Checking → Running → Explaining*.
- Skeleton loaders, not spinners. Micro-transitions ≤ 200 ms; respect `prefers-reduced-motion`.
- Monospace for SQL, numbers right-aligned with tabular figures.

Design tokens (`styles/tokens.css`): `--bg`, `--surface`, `--surface-2`, `--border`, `--text`, `--text-muted`,
`--accent`, `--accent-contrast`, `--success`, `--warning`, `--danger`, `--radius`, `--radius-lg`.

## 3. Folder structure

```
frontend/src/app/
  core/
    api/            generated types + api-client.ts
    auth/           auth.store.ts auth.guard.ts csrf.interceptor.ts unauthorized.interceptor.ts
    sse/            event-stream.ts   (EventSource -> Observable/signal)
    theme/          theme.store.ts
  ui/               # our own small component kit
    button/ input/ textarea/ badge/ card/ kbd/ skeleton/ empty-state/ tooltip/ toast/
    dialog/ (CDK) drawer/ (CDK) tabs/ copy-button/ code-block/ data-table/ meter/ bar-chart/ sparkline/
  layout/
    app-shell/ sidebar/ top-bar/ spend-pill/ user-menu/
  features/
    login/          login.page.ts
    ask/            ask.page.ts ask.store.ts
                    question-composer/ pipeline-progress/ answer-card/ result-table/
                    sql-panel/ tables-used/ why-tables-drawer/ feedback-bar/
    history/        history.page.ts history.store.ts history-list-item/
    schema/         schema.page.ts table-card/ table-detail-drawer/
    spend/          spend.page.ts spend.store.ts kpi-tiles/ daily-spend-chart/
                    spend-by-model/ spend-by-step/ budget-meter/ recent-calls-table/
  app.routes.ts app.config.ts
```

One component per folder: `*.ts`, `*.html`, optional `*.css`, `*.spec.ts`. Components ≤ ~150 lines of TS;
templates ≤ ~120 lines — split into children otherwise.

## 4. Pages

| Route | Page | Key components |
| --- | --- | --- |
| `/login` | Login | for the owner only, not linked; visitors become guests automatically |
| `/unavailable` | Session ended or demo busy | one button to start again |
| `/ask` | Ask (default) | question-composer, pipeline-progress, answer-card, result-table, sql-panel, tables-used, why-tables-drawer, feedback-bar |
| `/history` | History | searchable list, status badges, cost per question, re-run |
| `/schema` | Schema explorer | table cards grid with search; drawer with columns, description, relations |
| `/spend` | LLM expense tracker | KPI tiles (today / month / per question avg), budget meter, daily bars, by model, by pipeline step, recent calls |

The **spend pill** in the top bar shows month-to-date ₹ and budget % on every page; it turns amber at 80 % and
red at 100 %. It refreshes after each answered question.

## 5. Ask page flow

1. `question-composer` → `askStore.submit(text)` → `POST /api/questions` → `question_id`.
2. `askStore` opens `GET /api/questions/{id}/events` via `event-stream.ts`; each event updates signals.
3. `pipeline-progress` renders stage chips from `askStore.stage()`.
4. `retrieval` event fills `tables-used` and the `why-tables-drawer` data.
5. `sql` event fills `sql-panel` (highlighted, copy button).
6. `result` event fills `result-table` (virtual scroll, CSV export link).
7. `answer` event fills `answer-card` (summary + assumptions + cost of this question).
8. `error` event shows an inline error card with the stage that failed and a retry button.

## 6. Auth

- `auth.store.ts` holds `user` signal; `GET /api/auth/me` on app start.
- `auth.guard.ts` starts a guest session for new visitors on every route.
- `csrf.interceptor.ts` copies the `csrf_token` cookie into `X-CSRF-Token` on POST/PUT/DELETE.
- `unauthorized.interceptor.ts` goes to `/unavailable` on 401.
- Dev: `proxy.conf.json` maps `/api` → `http://backend:8000` so cookies are same-origin.

## 7. Accessibility

Keyboard reachable everything; focus rings visible; CDK focus trap in dialogs and drawers; live region for
pipeline progress; tables with proper headers; colour never the only signal (icons + text on badges).
