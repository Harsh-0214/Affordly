"""Explanations are text with references to facts. Only the app turns a fact into a figure."""

import re
from calendar import month_name
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import date
from enum import StrEnum

from affordly.domain.money import format_cents
from affordly.domain.periods import Month


class FactKind(StrEnum):
    MONEY = "money"
    DATE = "date"
    MONTH = "month"
    """One month of the calendar, as 2026-03. MONTHS is a number of them."""
    MONTHS = "months"
    DAYS = "days"
    COUNT = "count"
    SHOPS = "shops"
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


def fact_text(fact: Fact) -> str:
    """The value in words, for text that is written on the server."""
    match fact.kind:
        case FactKind.MONEY:
            return format_cents(int(fact.value))
        case FactKind.DATE:
            day = date.fromisoformat(str(fact.value))
            return f"{month_name[day.month]} {day.day}, {day.year}"
        case FactKind.MONTH:
            month = Month.parse(str(fact.value))
            return f"{month_name[month.month]} {month.year}"
        case FactKind.MONTHS | FactKind.DAYS | FactKind.SHOPS:
            unit = fact.kind.value.removesuffix("s")
            return f"{fact.value} {unit}{'' if fact.value == 1 else 's'}"
        case _:
            return str(fact.value)


def fill_in(template: str, facts: Sequence[Fact]) -> str:
    known = {fact.id: fact_text(fact) for fact in facts}
    return "".join(
        known[segment.fact] if segment.fact else segment.text or ""
        for segment in to_segments(template, facts)
    )
