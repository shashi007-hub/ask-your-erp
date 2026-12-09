"""Query results moving through the pipeline. Cells are whatever the DB driver returns."""

from dataclasses import dataclass

Row = tuple[object, ...]


@dataclass(frozen=True)
class ResultSet:
    columns: tuple[str, ...]
    rows: tuple[Row, ...]
    truncated: bool  # more rows existed than we fetched
    elapsed_ms: int

    @property
    def row_count(self) -> int:
        return len(self.rows)
