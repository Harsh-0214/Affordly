"""Stretches with no transactions, which usually mean a statement was never imported."""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, timedelta
from itertools import pairwise

# Shorter than any monthly statement, since purchases do not land exactly on its first and last day.
MIN_GAP_DAYS = 21
# How many transactions we would have expected in the gap, at the account's usual pace. An account
# that is rarely used has quiet months, so only a surprising silence counts.
MIN_EXPECTED = 8


@dataclass(frozen=True)
class Gap:
    first_day: date
    last_day: date


def find_gaps(days: Iterable[date]) -> list[Gap]:
    """The quiet stretches in one account, given the day of each of its transactions."""
    ordered = sorted(days)
    gaps = []
    for before, after in pairwise(ordered):
        quiet = (after - before).days - 1
        other_days = (ordered[-1] - ordered[0]).days + 1 - quiet
        if quiet >= MIN_GAP_DAYS and len(ordered) * quiet >= MIN_EXPECTED * other_days:
            gaps.append(Gap(before + timedelta(days=1), after - timedelta(days=1)))
    return gaps
