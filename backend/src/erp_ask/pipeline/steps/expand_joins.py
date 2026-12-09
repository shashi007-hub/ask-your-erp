"""Adds the bridge tables and exact join conditions that connect the best-ranked tables.

Retrieval finds the tables a question is about; it often misses the table in between (an order
line between an order and a product). The join graph supplies it, and the prompt gets the
conditions so the SQL writer does not guess them.
"""

from collections.abc import Callable

from erp_ask.domain.schema import ScoredTable
from erp_ask.indexing.join_graph import JoinGraph
from erp_ask.pipeline.context import QuestionContext
from erp_ask.pipeline.events import Stage

BridgeFor = Callable[[str], ScoredTable | None]  # table name -> how to show it in the prompt


class ExpandJoins:
    stage: Stage = "retrieving"

    def __init__(self, graph: JoinGraph, bridge_for: BridgeFor, terminals: int = 5) -> None:
        self._graph = graph
        self._bridge_for = bridge_for
        self._terminals = terminals

    async def run(self, ctx: QuestionContext) -> None:
        names = [t.table.name for t in ctx.tables]
        terminals = names[: self._terminals]
        edges = self._graph.connect(terminals, preferred=frozenset(names))
        edges += [e for e in self._graph.edges_between(terminals) if e not in edges]
        have = set(names)
        for edge in edges:
            for table in (edge.child, edge.parent):
                if table not in have and (bridge := self._bridge_for(table)) is not None:
                    ctx.tables.append(bridge)
                    have.add(table)
        ctx.joins = edges
