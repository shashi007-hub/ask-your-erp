import uuid

from erp_ask.domain.schema import SchemaColumn, SchemaTable
from erp_ask.indexing.describer import Describer
from erp_ask.llm.models_config import ModelCatalog
from erp_ask.llm.stub import StubLLMClient
from erp_ask.settings import REPO_ROOT

TABLES = [SchemaTable(n, (SchemaColumn("id", "integer"),), label=n) for n in ("a_x", "b_y", "c_z")]


async def test_describes_in_batches_and_keeps_only_known_tables() -> None:
    llm = StubLLMClient()
    reply = '```json\n{"a_x": "Rows of A.", "b_y": "Rows of B.", "evil": "ignored"}\n```'
    llm.add_rule("describe_schema", "table: a_x", reply)
    llm.add_rule("describe_schema", "table: c_z", "not json at all")
    describer = Describer(llm, ModelCatalog.load(REPO_ROOT / "config/models.yaml"), batch_size=2)
    seen: list[int] = []

    found = await describer.describe(TABLES, uuid.uuid4(), seen.append)

    assert found == {"a_x": "Rows of A.", "b_y": "Rows of B."}  # a bad batch is skipped, not fatal
    assert sorted(seen) == [1, 2]
