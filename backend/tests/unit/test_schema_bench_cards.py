import json
from pathlib import Path

from erp_ask.eval.schema_bench import load_subset


def test_generated_card_puts_name_and_description_on_the_bare_text(tmp_path: Path) -> None:
    folder = tmp_path / "tiny"
    (folder / "qrels").mkdir(parents=True)
    docs = [
        {"_id": "dw__fclt_rooms", "text": "| room | bldg |"},
        {"_id": "dw__other", "text": "| x |"},
    ]
    (folder / "corpus.jsonl").write_text("\n".join(json.dumps(d) for d in docs))
    (folder / "queries.jsonl").write_text(json.dumps({"_id": "0", "text": "rooms?"}))
    (folder / "qrels" / "test.tsv").write_text("q\td\ts\n0\tdw__fclt_rooms\t1\n")

    subset = load_subset("tiny", root=tmp_path, cards={"dw__fclt_rooms": "One row per room."})

    texts = {c.key: c.text for c in subset.docs["dw"]}
    assert texts["dw__fclt_rooms"] == "TABLE fclt_rooms — One row per room.\n| room | bldg |"
    assert texts["dw__other"] == "table other\n| x |"  # undescribed tables keep name + bare text
    described = {c.key: c.description for c in subset.docs["dw"]}
    assert described == {"dw__fclt_rooms": "One row per room.", "dw__other": ""}
    assert subset.queries[0].gold == frozenset({"dw__fclt_rooms"})


def test_join_expansion_adds_the_bridge_table() -> None:
    from erp_ask.eval.schema_bench_joins import expand
    from erp_ask.indexing.join_graph import JoinEdge, JoinGraph

    graph = JoinGraph(
        [JoinEdge("d__line", "order_id", "d__order"), JoinEdge("d__line", "p", "d__product")]
    )

    # App settings bridge only through Odoo-style names (order -> order_line); generic: FK distance.
    assert expand(["d__order", "d__product"], graph) == ["d__order", "d__product"]
    assert expand(["d__order", "d__product"], graph, generic=True)[-1] == "d__line"
    assert expand(["d__order"], None) == ["d__order"]
