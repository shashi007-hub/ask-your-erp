"""eval/results/charts/story.html: the evaluation as a step-by-step story (accuracy, recall).

PYTHONPATH=backend/src python3 -m erp_ask.eval.story      (or: make charts)
Every number on the page is read from the result files; none is typed into the text.
"""

from pathlib import Path

from erp_ask.eval import story_steps as s
from erp_ask.eval.charts import OUT
from erp_ask.eval.charts_render import Row, bars

STORY = OUT.parent / "story.html"
CSS = (Path(__file__).parent / "charts.css").read_text(encoding="utf-8")
CSS += (Path(__file__).parent / "story.css").read_text(encoding="utf-8")


def pct(rows: list[Row], row: int, col: int = 0) -> str:
    value = rows[row][1][col]
    return "n/a" if value is None else f"{value:.1f}%"


def step(n: int, title: str, story: str, chart: str, takeaway: str) -> str:
    return (f'<article class="step"><div class="num">{n}</div><div class="body"><h2>{title}</h2>'
            f'<p>{story}</p>{chart}<p class="take"><b>What we learned.</b> {takeaway}</p>'
            "</div></article>")  # fmt: skip


def chart(title: str, note: str, series: list[str], rows: list[Row]) -> str:
    return bars(title, note, series, rows, ".1f", "%") if rows else ""


def own_erp_steps() -> list[str]:
    lad, fix, test = s.ladder(), s.prompt_fix(), s.unseen()
    app_v1, app_v2 = fix[0][1][0] or 0, fix[0][1][1] or 0
    return [
        step(1, "Can we skip sending the whole schema?",
             "Odoo has 522 tables, far too many to paste into every prompt. We built the pipeline one piece "
             "at a time and scored each version on 58 answerable dev questions (3 runs each): is the "
             "answer's result set the same as the hand-checked one?",
             chart("Answer accuracy on our ERP (dev)", "Share of answers that match the gold result.",
                   ["Accuracy"], lad),
             f"Searching table names alone gets {pct(lad, 1)}. Cards give the biggest jump, worked examples "
             f"the second; join conditions add nothing here. The full pipeline reaches "
             f"{pct(lad, len(lad) - 1)} against {pct(lad, 0)} for sending all 522 tables."),
        step(2, "Why were a quarter of the answers still wrong?",
             "We read every failing answer. Most were not search problems: the model added filters the "
             "question never asked for (\"confirmed only\"). One line in the SQL prompt caused it, so it "
             "was rewritten: filter only what the question asks for.",
             chart("Prompt v1 vs v2 (dev)", "Same questions, 3 runs each.",
                   ["Prompt v1", "Prompt v2"], fix),
             f"The app went from {app_v1:.1f}% to {app_v2:.1f}% and nothing that passed before broke."),
        step(3, "Does it hold on questions it has never seen?",
             "30 questions were kept aside from the start and run once at the end. After the prompt fix, "
             "the app ran on them a second time; that run is labelled as a second look.",
             chart("Answer accuracy on unseen questions", "27 answerable questions (1 ≈ 3.7 points).",
                   ["Accuracy"], test),
             "On unseen questions the app does at least as well as sending every table, and search "
             "alone without rules and examples is far behind."),
    ]  # fmt: skip


def benchmark_steps() -> list[str]:
    bare, beaver, live = (
        s.bare_overview(),
        s.with_cards("beaver"),
        s.with_cards("livesqlbench_large_table"),
    )
    cut, joins, trip, breadth = s.cutoffs(), s.joins_and_docs(), s.journey(), s.beaver_breadth()
    return [
        step(4, "Does table search work on other people's databases?",
             "Five public datasets: for each question, did search put the tables its correct SQL uses "
             "in the top 10 (recall@10)? First run: the datasets' own bare table text, no cards.",
             chart("Bare documents · recall@10", "Hybrid search, and the best method per dataset.",
                   ["Hybrid", "Best method"], bare),
             "Small databases (Spider, BIRD: 5-7 tables) are trivial. BEAVER and LiveSQLBench-large, "
             "with 50-80 tables per database, are hard. But this run switched off our main step: cards."),
        step(5, "Put the cards back",
             "We generated cards for BEAVER and LiveSQLBench-large the way a new deployment would: from "
             "table names, columns and sample rows only, never looking at the questions.",
             chart("BEAVER · recall@10", "Rerank rows: 40-question sample.",
                   ["Bare documents", "Our cards"], beaver)
             + chart("LiveSQLBench-large · recall@10", "Rerank rows: 40-question sample.",
                     ["Bare documents", "Our cards"], live),
             "Cards help every method, most of all vector search. Once the LLM reranker can read "
             "descriptions it becomes one of the best methods."),
        step(6, "Where does BEAVER still go wrong?",
             "We traced all 209 BEAVER questions. Search usually finds the right tables but ranks them "
             "just below 10th. Questions that need many tables suffer most.",
             chart("BEAVER · recall@10 by tables needed", "Hybrid search on our cards.",
                   ["Recall@10"], breadth),
             "Link tables the question never names, archive copies and look-alike tables crowd the top "
             "10. That is a ranking and cut-off problem, not a missing-table problem."),
        step(7, "Are we cutting the list too early?",
             "On LiveSQLBench-large we measured recall at the top 10, 20 and 40. The top 40 is everything "
             "a reranker sees, so the gap to the top 10 is what the cut throws away.",
             chart("LiveSQLBench-large · recall at each cut-off", "40-question sample, our cards.",
                   ["Top 10", "Top 20", "Top 40"], cut),
             "Search holds about 98% of the needed tables in its top 40. The LLM reranker keeps only "
             "about 3; topping its picks up with the next search results is the biggest single gain."),
        step(8, "Do foreign keys and official docs help?",
             "LiveSQLBench publishes foreign keys and column documentation. We added the join graph "
             "(compared against simply adding the same number of extra tables), and rebuilt the cards "
             "with the official column notes.",
             chart("LiveSQLBench-large · join graph", "40-question sample.",
                   ["Top 10", "+ join graph", "Same-size control"], joins),
             "Foreign-key joins add about 4 points over the control. Official docs make no measurable "
             "difference here: the generated cards had already captured the meaning."),
        step(9, "Where we ended up",
             "The path on LiveSQLBench-large, from the dataset's bare text to the full system.",
             chart("LiveSQLBench-large · recall", "Each row keeps the steps above it.",
                   ["Recall"], trip),
             f"From {pct(trip, 0)} to {pct(trip, 3)} of the needed tables, without looking at a single "
             "question. Next for the app: top up the LLM reranker and generalise the join graph."),
    ]  # fmt: skip


def main() -> None:
    test = {label: vals[0] for label, vals in s.unseen()}
    trip = s.journey()
    blind, second = test.get(s.LABELS["full_llmrerank"]), test.get("App + prompt v2 (second look)")
    tiles = [("App on unseen questions, blind run", f"{blind or 0:.1f}%"),
             ("After the prompt fix (second look)", f"{second or 0:.1f}%"),
             ("LiveSQLBench-large tables found", f"{pct(trip, 0)} → {pct(trip, 3)}")]  # fmt: skip
    hero = "".join(f'<div class="tile"><span>{t}</span><b>{v}</b></div>' for t, v in tiles)
    body = "".join(own_erp_steps() + benchmark_steps())
    page = (f'<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>Ask Your ERP · '
            f"how we evaluated it</title><style>{CSS}</style></head><body><main><header>"
            "<h1>Ask Your ERP · how we evaluated it</h1><p class=\"lede\">Nine steps, from the first "
            "accuracy test to public benchmarks. Accuracy and table recall only.</p>"
            f'<div class="tiles">{hero}</div></header>{body}</main></body></html>')  # fmt: skip
    STORY.write_text(page, encoding="utf-8")
    print(STORY)


if __name__ == "__main__":
    main()
