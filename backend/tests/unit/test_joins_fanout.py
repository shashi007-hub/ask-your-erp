from erp_ask.domain.schema import SchemaCatalog, SchemaColumn, SchemaTable
from erp_ask.indexing.join_graph import JoinGraph
from erp_ask.sql.fanout import fanout_findings


def table(name: str, *refs: tuple[str, str]) -> SchemaTable:
    cols = [SchemaColumn("id", "integer")] + [SchemaColumn(c, "integer", t) for c, t in refs]
    return SchemaTable(name, tuple(cols))


AUDIT = [("create_uid", "res_users"), ("write_uid", "res_users")]
CATALOG = SchemaCatalog((
    table("res_users", ("partner_id", "res_partner")),
    table("res_partner", *AUDIT),
    table("sale_order", ("partner_id", "res_partner"), *AUDIT),
    table("sale_order_line", ("order_id", "sale_order"), ("product_id", "product_product"), *AUDIT),
    table("product_product", ("product_tmpl_id", "product_template"), *AUDIT),
    table("product_template", *AUDIT),
))  # fmt: skip
GRAPH = JoinGraph.from_catalog(CATALOG)


def test_join_paths_never_route_through_audit_columns() -> None:
    assert all(e.column not in ("create_uid", "write_uid") for e in GRAPH.edges)
    # product_template and sale_order are linked only through audit columns besides the real path
    path = GRAPH.shortest_path("product_template", "sale_order")
    assert path is not None
    assert [e.condition for e in path] == [
        "product_product.product_tmpl_id = product_template.id",
        "sale_order_line.product_id = product_product.id",
        "sale_order_line.order_id = sale_order.id",
    ]


def test_join_and_prompt_use_the_referenced_key_when_it_is_not_id() -> None:
    hook = SchemaColumn("modhook", "text", "panel_models", ref_column="modkey")
    plants = SchemaTable("plants", (hook,))
    graph = JoinGraph.from_catalog(SchemaCatalog((plants, SchemaTable("panel_models", ()))))
    assert [e.condition for e in graph.edges] == ["plants.modhook = panel_models.modkey"]
    assert plants.as_prompt() == "plants(modhook text -> panel_models.modkey)"
    flow = SchemaColumn("FlowId", "text", "DataFlow", ref_column="RecordRegistry")
    assert SchemaTable("Audit Log", (flow,)).as_prompt() == (
        '"Audit Log"("FlowId" text -> "DataFlow"."RecordRegistry")'
    )


def test_steiner_tree_adds_the_bridge_tables_between_ranked_tables() -> None:
    edges = GRAPH.connect(["sale_order", "product_template", "res_partner"])
    tables = {t for e in edges for t in (e.child, e.parent)}
    assert {"sale_order_line", "product_product"} <= tables
    assert "res_users" not in tables


def test_fanout_check_catches_double_counting_on_the_dedicated_question() -> None:
    # own-erp q51: total value of confirmed sales orders that include Office Chair Black
    wrong = (
        "SELECT SUM(o.amount_total) FROM sale_order o JOIN sale_order_line l ON l.order_id = o.id "
        "JOIN product_product pp ON pp.id = l.product_id WHERE o.state = 'sale'"
    )
    right = (
        "SELECT SUM(o.amount_total) FROM sale_order o WHERE o.state = 'sale' AND EXISTS "
        "(SELECT 1 FROM sale_order_line l WHERE l.order_id = o.id)"
    )
    [finding] = fanout_findings(wrong, GRAPH.children_of)
    assert "sale_order_line" in finding
    assert fanout_findings(right, GRAPH.children_of) == []
