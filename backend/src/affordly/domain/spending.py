"""What was spent, where, and how it compares with last month."""

from collections import defaultdict
from collections.abc import Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal
from itertools import accumulate

from affordly.domain.categories import MONEY_IN, Category
from affordly.domain.ledger import Entry
from affordly.domain.money import round_cents
from affordly.domain.periods import DAYS_PER_MONTH, Month

# Statements rarely start on the 1st, so a month still counts as full if a few days are missing.
EDGE_DAYS = 4
MONTHS_TO_AVERAGE = 3
MONTHS_TO_SHOW = 6
STALE_ACCOUNT_DAYS = 62
WORTH_TRIMMING_CENTS = 2_000
MOST_TO_TRIM = 5


@dataclass(frozen=True)
class CategoryChange:
    category: str
    current_cents: int
    previous_cents: int

    @property
    def change_cents(self) -> int:
        return self.current_cents - self.previous_cents


@dataclass(frozen=True)
class MonthComparison:
    month: Month
    through_day: int
    is_partial: bool
    has_previous: bool
    current_cents: int
    previous_cents: int
    categories: list[CategoryChange]
    current_running_cents: list[int]
    previous_running_cents: list[int]


@dataclass(frozen=True)
class MonthTotals:
    month: Month
    in_cents: int
    out_cents: int
    is_partial: bool

    @property
    def kept_cents(self) -> int:
        return self.in_cents - self.out_cents


@dataclass(frozen=True)
class TypicalMonth:
    """Average monthly spending. `months` is 0 when it had to be scaled up from a few weeks."""

    by_category: dict[str, int]
    months: int

    @property
    def total_cents(self) -> int:
        return sum(self.by_category.values())


def spent_by_category(entries: Iterable[Entry], start: date, end: date) -> dict[str, int]:
    totals: dict[str, int] = defaultdict(int)
    for entry in entries:
        if entry.is_spending and start <= entry.posted_on <= end:
            totals[entry.category] += entry.spent_cents
    return dict(totals)


def running_totals(entries: Iterable[Entry], start: date, end: date) -> list[int]:
    """Total spent so far at the end of each day, from start to end."""
    by_day: dict[date, int] = defaultdict(int)
    for entry in entries:
        if entry.is_spending:
            by_day[entry.posted_on] += entry.spent_cents
    days = (start + timedelta(days=n) for n in range((end - start).days + 1))
    return list(accumulate(by_day[day] for day in days))


def available_months(entries: Iterable[Entry]) -> list[Month]:
    return sorted({Month.of(entry.posted_on) for entry in entries}, reverse=True)


def compare_with_previous(entries: Sequence[Entry], month: Month) -> MonthComparison:
    """Compare a month with the one before. A part month is compared with the same part of it."""
    previous = month.shift(-1)
    last_known = max(
        (e.posted_on for e in entries if Month.of(e.posted_on) >= month), default=month.last
    )
    through = min(last_known, month.last)
    is_partial = through < month.last
    previous_end = (
        date(previous.year, previous.month, min(through.day, previous.days))
        if is_partial
        else previous.last
    )
    now = spent_by_category(entries, month.first, through)
    before = spent_by_category(entries, previous.first, previous_end)
    categories = [
        CategoryChange(category, now.get(category, 0), before.get(category, 0))
        for category in now.keys() | before.keys()
    ]
    categories.sort(key=lambda c: (-c.current_cents, c.category))
    has_previous = any(e.posted_on <= previous_end for e in entries)
    return MonthComparison(
        month=month,
        through_day=through.day,
        is_partial=is_partial,
        has_previous=has_previous,
        current_cents=sum(now.values()),
        previous_cents=sum(before.values()),
        categories=categories,
        current_running_cents=running_totals(entries, month.first, through),
        previous_running_cents=(
            running_totals(entries, previous.first, previous.last) if has_previous else []
        ),
    )


def monthly_totals(entries: Sequence[Entry]) -> list[MonthTotals]:
    """Money in and out for recent months, oldest first."""
    return every_month(entries)[-MONTHS_TO_SHOW:]


def every_month(entries: Sequence[Entry]) -> list[MonthTotals]:
    """Money in and out for each month, oldest first.

    A month is left out unless every current account has statements from its start. With the pay
    but not the card, for example, it would look as if hardly anything was spent.
    """
    if not entries:
        return []
    first_days: dict[str, date] = {}
    last_days: dict[str, date] = {}
    for entry in entries:
        account, day = entry.account_id, entry.posted_on
        first_days[account] = min(first_days.get(account, day), day)
        last_days[account] = max(last_days.get(account, day), day)
    newest = max(last_days.values())
    current = [a for a, last in last_days.items() if (newest - last).days <= STALE_ACCOUNT_DAYS]
    covered_from = max(first_days[account] for account in current)
    covered_to = min(last_days[account] for account in current)
    totals: dict[Month, list[int]] = defaultdict(lambda: [0, 0])
    for entry in entries:
        month = totals[Month.of(entry.posted_on)]
        if entry.is_spending:
            month[1] += entry.spent_cents
        elif entry.category in MONEY_IN:
            month[0] += entry.amount_cents
    return [
        MonthTotals(month, came_in, went_out, is_partial=(month.last - covered_to).days > EDGE_DAYS)
        for month, (came_in, went_out) in sorted(totals.items())
        if (covered_from - month.first).days <= EDGE_DAYS
    ]


@dataclass(frozen=True)
class MonthGrid:
    """Everything, like a spreadsheet: a row for each category and a column for each month."""

    months: list[Month]
    rows: list[tuple[str, list[int]]]
    in_cents: list[int]
    out_cents: list[int]


def month_grid(entries: Sequence[Entry]) -> MonthGrid:
    """Every month from the first statement to the last, oldest first. Quiet months stay in."""
    if not entries:
        return MonthGrid([], [], [], [])
    known = available_months(entries)
    months = [known[-1]]
    while months[-1] < known[0]:
        months.append(months[-1].shift(1))
    place = {month: index for index, month in enumerate(months)}
    rows: dict[str, list[int]] = defaultdict(lambda: [0] * len(months))
    came_in = [0] * len(months)
    for entry in entries:
        index = place[Month.of(entry.posted_on)]
        if entry.is_spending:
            rows[entry.category][index] += entry.spent_cents
        elif entry.category in MONEY_IN:
            came_in[index] += entry.amount_cents
    return MonthGrid(
        months=months,
        rows=sorted(rows.items(), key=lambda row: (-sum(row[1]), row[0])),
        in_cents=came_in,
        out_cents=[sum(cells[index] for cells in rows.values()) for index in range(len(months))],
    )


def typical_month(entries: Sequence[Entry]) -> TypicalMonth:
    """Average up to three recent full months, account by account.

    Averaging per account matters: with six months of chequing and one of a credit card,
    averaging everything together would understate the card.
    """
    by_account: dict[str, list[Entry]] = defaultdict(list)
    newest = max((entry.posted_on for entry in entries), default=date.min)
    for entry in entries:
        by_account[entry.account_id].append(entry)

    totals: dict[str, int] = defaultdict(int)
    months_used: list[int] = []
    for account_entries in by_account.values():
        if (newest - max(e.posted_on for e in account_entries)).days > STALE_ACCOUNT_DAYS:
            continue
        averages, months = _typical_for_account(account_entries)
        months_used.append(months)
        for category, cents in averages.items():
            totals[category] += cents
    positive = {category: cents for category, cents in totals.items() if cents > 0}
    return TypicalMonth(positive, min(months_used, default=0))


def room_to_trim(typical: Mapping[str, int], needs: Collection[str]) -> list[tuple[str, int]]:
    """The few things a person could spend less on, biggest first. Food has room, rent does not."""
    found = [
        (category, cents)
        for category, cents in typical.items()
        if cents >= WORTH_TRIMMING_CENTS
        and category != Category.FEES
        and (category == Category.GROCERIES or category not in needs)
    ]
    return sorted(found, key=lambda pair: (-pair[1], pair[0]))[:MOST_TO_TRIM]


def _typical_for_account(entries: Sequence[Entry]) -> tuple[dict[str, int], int]:
    first = min(entry.posted_on for entry in entries)
    last = max(entry.posted_on for entry in entries)
    full = [
        month
        for month in available_months(entries)
        if (month.first >= first or (first - month.first).days <= EDGE_DAYS)
        and (month.last <= last or (month.last - last).days <= EDGE_DAYS)
    ][:MONTHS_TO_AVERAGE]
    if full:
        in_full_months = [entry for entry in entries if Month.of(entry.posted_on) in full]
        totals = spent_by_category(in_full_months, first, last)
        return {c: round_cents(Decimal(t) / len(full)) for c, t in totals.items()}, len(full)
    days = max((last - first).days + 1, 7)
    scale = max(DAYS_PER_MONTH / days, Decimal(1))
    totals = spent_by_category(entries, first, last)
    return {c: round_cents(t * scale) for c, t in totals.items()}, 0
