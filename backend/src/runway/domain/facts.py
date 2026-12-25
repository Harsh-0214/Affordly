"""Explanations are text with references to facts. Only the app turns a fact into a figure."""

import re
from collections.abc import Iterable
from dataclasses import dataclass
from enum import StrEnum


class FactKind(StrEnum):
    MONEY = "money"
    DATE = "date"
    MONTHS = "months"
    TEXT = "text"
    MERCHANT = "merchant"
    CATEGORY = "category"


@dataclass(frozen=True)
class Fact:
    id: str
    kind: FactKind
    value: int | str
    meaning: str


@dataclass(frozen=True)
class Segment:
    """Either plain text or a reference to a fact, never both."""

    text: str | None = None
    fact: str | None = None


_REFERENCE = re.compile(r"\{([a-z0-9_]+)\}")


def to_segments(template: str, facts: Iterable[Fact]) -> list[Segment]:
    """Split "You have {spare_now} left" into parts. An unknown fact is an error."""
    known = {fact.id for fact in facts}
    segments: list[Segment] = []
    for index, part in enumerate(_REFERENCE.split(template)):
        if index % 2:
            if part not in known:
                raise ValueError(f"unknown fact {part}")
            segments.append(Segment(fact=part))
        elif part:
            segments.append(Segment(text=part))
    return segments
