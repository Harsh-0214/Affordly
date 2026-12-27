"""How an account's balance moved, worked back from balances we know. Nothing here is a guess.

For a card or a loan, the balance is what is owed, so a purchase (a negative amount) adds to it.
"""

from collections import defaultdict
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from enum import StrEnum
from itertools import accumulate

from affordly.domain.accounts import INVESTABLE, OWED, AccountKind
from affordly.domain.gaps import Gap
from affordly.domain.ledger import Entry
from affordly.domain.periods import Month

# A balance is often read a few days after the last purchase. Any later and rows may be missing,
# unless the account is always that quiet, such as savings with one deposit a month.
MAX_DAYS_PAST = 7
MAX_QUIET_DAYS = 45
# With this many days of transactions expected since the last one, some are probably missing.
SURPRISING_DAYS = 2
PROGRESS_POINTS = 30
DAY = timedelta(days=1)


@dataclass(frozen=True)
class Point:
    """What the account held, or what was owed, at the end of a day."""

    day: date
    cents: int


class NoLine(StrEnum):
    NO_BALANCE = "no_balance"
    NO_HISTORY = "no_history"
    """Too few transactions to work with, or investments, whose value moves on its own."""
    GAP = "gap"
    """Days are missing between the transactions and every balance we know."""
    OUT_OF_DATE = "out_of_date"
    """The newest balance is well past the last transaction."""


@dataclass(frozen=True)
class History:
    known: list[Point]
    lines: list[list[Point]]
    """One for each unbroken stretch, with a point for every day. They never cross a gap."""
    reason: NoLine | None
    """Why there is no line, or why it stops well before the newest balance."""
    is_current: bool = False
    """Whether the last line goes up to the last transaction."""


@dataclass(frozen=True)
class Progress:
    points: list[Point]
    is_line: bool
    """False when these are only balances we know, with nothing to say about the days between."""

    @property
    def change_cents(self) -> int:
        return self.points[-1].cents - self.points[0].cents


@dataclass(frozen=True)
class MonthFlow:
    month: Month
    in_cents: int
    out_cents: int


def balance_history(
    kind: AccountKind,
    known: Mapping[date, int],
    moved: Mapping[date, int],
    gaps: Sequence[Gap],
) -> History:
    """`moved` is the sum of the transactions of each day that has any."""
    points = [Point(day, known[day]) for day in sorted(known)]
    if not points:
        return History([], [], NoLine.NO_BALANCE)
    if kind in INVESTABLE or not moved:
        return History(points, [], NoLine.NO_HISTORY)
    starts = [min(moved), *(gap.last_day + DAY for gap in gaps)]
    ends = [*(gap.first_day - DAY for gap in gaps), max(moved)]
    # A balance from inside a gap still tells about the days before it, not about those after.
    limits = [*(gap.last_day - DAY for gap in gaps), date.max]
    sign = -1 if kind in OWED else 1
    stretches = []
    for start, end, limit in zip(starts, ends, limits, strict=True):
        usable = _usable(start, end, limit, known, moved)
        stretches.append(_stretch(start, end, usable, known, moved, sign))
    lines = [line for line in stretches if len(line) > 1]
    reason = None
    if points[-1].day > _latest_balance(starts[-1], ends[-1], moved):
        reason = NoLine.OUT_OF_DATE
    elif not any(stretches):
        reason = NoLine.GAP
    elif not lines:
        reason = NoLine.NO_HISTORY
    return History(points, lines, reason, is_current=len(stretches[-1]) > 1)


def _latest_balance(start: date, end: date, moved: Mapping[date, int]) -> date:
    """The last day on which a balance can still belong to these transactions.

    It is the last day of a silence that is no surprise at the account's usual pace.
    """
    active_days = sum(start <= day <= end for day in moved)
    span = (end - start).days + 1
    unsurprising = (SURPRISING_DAYS * span - 1) // active_days
    return end + timedelta(days=max(MAX_DAYS_PAST, min(unsurprising, MAX_QUIET_DAYS)))


def _usable(
    start: date, end: date, limit: date, known: Mapping[date, int], moved: Mapping[date, int]
) -> list[date]:
    # The end of the day before the stretch is the same moment as its start.
    latest = min(_latest_balance(start, end, moved), limit)
    return sorted(day for day in known if start - DAY <= day <= latest)


def _stretch(
    start: date,
    end: date,
    usable: Sequence[date],
    known: Mapping[date, int],
    moved: Mapping[date, int],
    sign: int,
) -> list[Point]:
    """Each day of a stretch with no gap, using the nearest balance on or after it, or the last."""
    if not usable:
        return []
    days = [start + timedelta(days=n) for n in range((end - start).days + 1)]
    so_far = dict(zip(days, accumulate(sign * moved.get(day, 0) for day in days), strict=True))
    so_far[start - DAY] = 0
    line = []
    place = 0
    for day in days:
        while place < len(usable) - 1 and usable[place] < day:
            place += 1
        anchor = usable[place]
        line.append(Point(day, known[anchor] + so_far[day] - so_far[min(anchor, end)]))
    return line


def recent_progress(history: History) -> Progress | None:
    """The last month of the line if it is up to date, else the balances we know, if any two."""
    if not history.known:
        return None
    is_line = history.is_current and history.reason is not NoLine.OUT_OF_DATE
    points = (history.lines[-1] if is_line else history.known)[-PROGRESS_POINTS:]
    return Progress(points, is_line) if len(points) > 1 else None


def month_flows(entries: Iterable[Entry], gaps: Sequence[Gap]) -> list[MonthFlow]:
    """Everything that came in and went out, newest month first.

    A quiet month is shown as zero. A month that falls inside a gap is left out, since we don't
    know what happened in it.
    """
    totals: dict[Month, list[int]] = defaultdict(lambda: [0, 0])
    for entry in entries:
        totals[Month.of(entry.posted_on)][entry.amount_cents < 0] += abs(entry.amount_cents)
    if not totals:
        return []
    month, oldest = max(totals), min(totals)
    flows = []
    while month >= oldest:
        missing = any(gap.first_day <= month.first and month.last <= gap.last_day for gap in gaps)
        if not missing:
            came_in, went_out = totals[month]
            flows.append(MonthFlow(month, came_in, went_out))
        month = month.shift(-1)
    return flows
