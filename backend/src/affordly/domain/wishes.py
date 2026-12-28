"""Sleeping on a purchase. Most of the pull is gone after a few days, more for bigger things."""

from datetime import date, timedelta
from enum import StrEnum

WAITS = ((50_00, 2), (250_00, 7), (1_000_00, 14))
"""Up to this price, this many days."""
LONGEST_WAIT = 30


class Decision(StrEnum):
    BOUGHT = "bought"
    SKIPPED = "skipped"


def days_to_wait(price_cents: int) -> int:
    return next((days for upto, days in WAITS if price_cents <= upto), LONGEST_WAIT)


def ready_on(price_cents: int, added_on: date) -> date:
    return added_on + timedelta(days=days_to_wait(price_cents))
