from erp_ask.eval.report import markdown_table, run_metrics, summarize_runs
from erp_ask.eval.scoring import QuestionScore


def _score(qid: str, correct: bool, answerable: bool = True) -> QuestionScore:
    recall = {"5": 1.0, "10": 1.0, "20": 1.0, "all": 1.0}
    return QuestionScore(
        id=qid, split="dev", domain="sales", answerable=answerable, status="answered",
        correct=correct, valid_sql=True, recall=recall, complete_set=True, cost_inr=0.5,
        latency_ms=1000,
    )  # fmt: skip


def test_metrics_split_answerable_from_refusals_and_table_shows_mean_and_spread() -> None:
    run1 = [_score("a", True), _score("b", False), _score("u", True, answerable=False)]
    run2 = [_score("a", True), _score("b", True), _score("u", False, answerable=False)]
    assert run_metrics(run1)["ex"] == 0.5
    assert run_metrics(run1)["correct_refusal"] == 1.0

    summary = summarize_runs([run1, run2])
    assert summary["ex"] == {"mean": 0.75, "std": 0.25}

    table = markdown_table(
        [{"config": {"name": "dense_names"}, "runs": 2, "summary": summary, "created_at": "x"}]
    )
    assert "| 1 | `dense_names` | 2 | 75.0 ± 25.0 |" in table
