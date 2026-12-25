"""Field types shared by several endpoints."""

from datetime import date
from typing import Annotated
from zoneinfo import available_timezones

from pydantic import AfterValidator, Field, StringConstraints

from affordly.domain.categories import OWN_KEY_PATTERN, Category
from affordly.domain.periods import Month

MAX_AMOUNT_CENTS = 10_000_000_000


def _known_time_zone(name: str) -> str:
    if name not in available_timezones():
        raise ValueError("Unknown time zone.")
    return name


def _month(text: str) -> str:
    try:
        return str(Month.parse(text))
    except ValueError as exc:
        raise ValueError("Use a month such as 2026-03.") from exc


type AnyCategory = Category | Annotated[str, StringConstraints(pattern=OWN_KEY_PATTERN)]
type TimeZone = Annotated[str, AfterValidator(_known_time_zone)]
type MonthText = Annotated[str, AfterValidator(_month)]
type Cents = Annotated[int, Field(ge=0, le=MAX_AMOUNT_CENTS)]
type PositiveCents = Annotated[int, Field(gt=0, le=MAX_AMOUNT_CENTS)]
type RecentDate = Annotated[date, Field(ge=date(2000, 1, 1), le=date(2100, 1, 1))]
type ShortName = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True, min_length=1, max_length=60, pattern=r"^[^\x00-\x1f]*$"
    ),
]
