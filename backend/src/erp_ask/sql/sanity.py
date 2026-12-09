"""Cheap checks on a result that often mean the SQL is wrong; findings become a retry hint."""

from dataclasses import dataclass
from decimal import Decimal

from erp_ask.domain.results import ResultSet

EXTREME = Decimal(10) ** 12
DUPLICATE_SHARE = 0.5  # more than half the rows are exact duplicates -> likely a join fan-out


@dataclass(frozen=True)
class SanityReport:
    findings: tuple[str, ...]

    @property
    def suspicious(self) -> bool:
        return bool(self.findings)

    def as_hint(self) -> str:
        return "The previous result looked wrong: " + "; ".join(self.findings)


def check(result: ResultSet) -> SanityReport:
    findings: list[str] = []
    if result.row_count == 0:
        findings.append("it returned no rows (check filters, state values and joins)")
    elif result.row_count > 1:
        distinct = len(set(map(_hashable, result.rows)))
        if distinct / result.row_count <= DUPLICATE_SHARE:
            findings.append("most rows are exact duplicates (a join may be multiplying rows)")
    findings.extend(_column_findings(result))
    return SanityReport(tuple(findings))


def _column_findings(result: ResultSet) -> list[str]:
    findings: list[str] = []
    for i, name in enumerate(result.columns):
        values = [row[i] for row in result.rows]
        if result.row_count > 1 and all(v is None for v in values):
            findings.append(f"column {name!r} is always NULL")
        numbers = [
            v for v in values if isinstance(v, int | float | Decimal) and not isinstance(v, bool)
        ]
        if any(abs(Decimal(str(v))) >= EXTREME for v in numbers):
            findings.append(
                f"column {name!r} has implausibly large values (possible double counting)"
            )
    return findings


def _hashable(row: tuple[object, ...]) -> tuple[str, ...]:
    return tuple(repr(v) for v in row)  # JSON cells (dicts) are not hashable
