"""Join graph over foreign keys: which tables connect, through which columns, at what cost.

Audit columns (create_uid, write_uid, ...) are dropped: joining through them links every table to
res_users and produces nonsense paths. Edges into busy hub tables cost more, so a path through a
real business table is preferred. With retrieval context, paths stay among the ranked tables
plus their line and link tables; a path that needs other tables is dropped (see `cost`).
All Odoo edges are declared FKs (`inferred` is always False here) and point at `id`; other
schemas (BIRD, LiveSQLBench) key on other columns, so the edge keeps the referenced column.
"""

import heapq
from dataclasses import dataclass

from erp_ask.domain.schema import SchemaCatalog, quote_ident

AUDIT_COLUMNS = frozenset({"create_uid", "write_uid"})
HUB_TABLES = frozenset({"res_users", "res_company", "res_currency", "uom_uom", "res_country"})
HUB_FACTOR = 2.0
LINK_COST = 1.5  # an unranked header->line table (sale_order_line) or many2many *_rel table
UNKNOWN_COST = 4.0  # any other table retrieval did not rank: Odoo has many incidental FKs
MAX_PATH_COST = 6.0  # with ranked tables known, costlier paths are left out, not guessed


@dataclass(frozen=True)
class JoinEdge:
    child: str  # table holding the foreign key
    column: str
    parent: str  # referenced table
    inferred: bool = False
    parent_column: str = "id"  # the referenced key (Odoo: always id; other schemas vary)

    @property
    def condition(self) -> str:
        q = quote_ident
        return f"{q(self.child)}.{q(self.column)} = {q(self.parent)}.{q(self.parent_column)}"

    def cost(self, preferred: frozenset[str] = frozenset()) -> float:
        """1 between ranked tables; unranked tables cost more unless they are line/link tables.
        Without ranked tables (no retrieval context) every edge costs 1: plain FK distance."""
        if not preferred or (self.child in preferred and self.parent in preferred):
            base = 1.0
        elif self.child.startswith(f"{self.parent}_") or self.child.endswith("_rel"):
            base = LINK_COST
        else:
            base = UNKNOWN_COST
        hub = self.parent in HUB_TABLES or self.child in HUB_TABLES
        return base * HUB_FACTOR if hub else base


class JoinGraph:
    def __init__(self, edges: list[JoinEdge]) -> None:
        self.edges = edges
        self._adjacent: dict[str, list[tuple[str, JoinEdge]]] = {}
        for e in edges:
            self._adjacent.setdefault(e.child, []).append((e.parent, e))
            self._adjacent.setdefault(e.parent, []).append((e.child, e))

    @classmethod
    def from_catalog(cls, catalog: SchemaCatalog) -> "JoinGraph":
        edges = [
            JoinEdge(t.name, c.name, c.references, parent_column=c.ref_column)
            for t in catalog.tables
            for c in t.columns
            if c.references and c.name not in AUDIT_COLUMNS and c.references != t.name
        ]
        return cls(edges)

    def children_of(self, parent: str) -> set[str]:
        """Tables with a foreign key to `parent` (one parent row -> many child rows)."""
        return {e.child for _, e in self._adjacent.get(parent, []) if e.parent == parent}

    def edges_between(self, tables: list[str]) -> list[JoinEdge]:
        """Every direct FK edge between two of the given tables."""
        wanted = set(tables)
        return [e for e in self.edges if e.child in wanted and e.parent in wanted]

    def shortest_path(
        self, start: str, goal: str, max_hops: int = 3, preferred: frozenset[str] = frozenset()
    ) -> list[JoinEdge] | None:
        """Dijkstra on edge cost; None when the tables are not within max_hops."""
        frontier: list[tuple[float, int, str, list[JoinEdge]]] = [(0.0, 0, start, [])]
        best: dict[str, float] = {start: 0.0}
        while frontier:
            cost, hops, node, path = heapq.heappop(frontier)
            if node == goal:
                return path
            if hops == max_hops:
                continue
            for nxt, edge in self._adjacent.get(node, []):
                new = cost + edge.cost(preferred)
                if new < best.get(nxt, float("inf")):
                    best[nxt] = new
                    heapq.heappush(frontier, (new, hops + 1, nxt, [*path, edge]))
        return None

    def connect(
        self, terminals: list[str], max_hops: int = 3, preferred: frozenset[str] = frozenset()
    ) -> list[JoinEdge]:
        """Steiner-tree approximation: grow a tree from the first (best-ranked) table, each time
        attaching the remaining terminal with the cheapest path to the tree. Paths through
        `preferred` tables (everything retrieval ranked) are cheaper."""
        if not terminals:
            return []
        tree, edges, remaining = {terminals[0]}, [], [t for t in terminals[1:] if t != terminals[0]]
        while remaining:
            limit = MAX_PATH_COST if preferred else float("inf")
            options = [
                (cost, target, p)
                for target in remaining
                for node in tree
                if (p := self.shortest_path(node, target, max_hops, preferred)) is not None
                and (cost := sum(e.cost(preferred) for e in p)) <= limit
            ]
            if not options:
                break  # the rest cannot be joined within max_hops; leave them unconnected
            _, target, path = min(options, key=lambda o: (o[0], terminals.index(o[1])))
            for e in path:
                if e not in edges:
                    edges.append(e)
                tree.update({e.child, e.parent})
            remaining.remove(target)
        return edges
