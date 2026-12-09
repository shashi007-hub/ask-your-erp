"""Schema cards: the searchable description of one table (docs/01-architecture.md section 3)."""

from dataclasses import dataclass
from typing import Literal

CardKind = Literal["table", "glossary", "example"]
DescriptionSource = Literal["override", "llm", "comment", "none"]


@dataclass(frozen=True)
class Card:
    kind: CardKind
    key: str  # table name
    text: str  # what gets embedded and searched
    description: str  # one or two sentences shown in the schema explorer
    source: DescriptionSource
    schema_hash: str  # structure only: re-describe when this changes


@dataclass(frozen=True)
class ScoredCard:
    card: Card
    score: float


@dataclass(frozen=True)
class CardRow:
    """A card as stored: the card, its vector and what the schema explorer lists."""

    card: Card
    embedding: list[float]
    label: str | None
    column_count: int
    row_estimate: int


@dataclass(frozen=True)
class CardSummary:
    key: str
    label: str | None
    description: str
    column_count: int
    row_estimate: int


@dataclass(frozen=True)
class IndexStatus:
    indexed: bool
    schema_hash: str
    card_count: int
    built_at: str | None
