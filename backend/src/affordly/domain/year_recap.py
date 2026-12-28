"""How a year went: what was kept, the best month, where the money went, and what changed."""

from collections import defaultdict
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import date
from enum import StrEnum

from affordly.domain.categories import Category
from affordly.domain.facts import Fact, FactKind, Segment, to_segments
from affordly.domain.ledger import Entry, rejoin
from affordly.domain.periods import Month
from affordly.domain.recap import A_VISIT, NOT_A_WIN
from affordly.domain.spending import MonthTotals, spent_by_category

MONTHS_FOR_A_YEAR = 3
NOTICEABLE_CENTS = 2_500
VISITS_OF_A_REGULAR = 12


class YearKind(StrEnum):
    BEST_MONTH = "best_month"
    BIGGEST_SLICE = "biggest_slice"
    WIN = "win"
    CREPT_UP = "crept_up"
    REGULAR = "regular"
    QUIET_DAYS = "quiet_days"


@dataclass(frozen=True)
class YearLine:
    kind: YearKind
    segments: list[Segment]
    facts: list[Fact]


@dataclass(frozen=True)
class YearRecap:
    year: int
    years: list[int]
    """Every year that has a recap, oldest first."""
    months: list[MonthTotals]
    """The finished months of the year, oldest first."""
    lines: list[YearLine]

    @property
    def in_cents(self) -> int:
        return sum(month.in_cents for month in self.months)

    @property
    def out_cents(self) -> int:
        return sum(month.out_cents for month in self.months)

    @property
    def is_whole(self) -> bool:
        return len(self.months) == 12


def year_recap(
    entries: Sequence[Entry], history: Iterable[MonthTotals], year: int | None
) -> YearRecap | None:
    """The newest year unless another is asked for. A few finished months are enough."""
    by_year: dict[int, list[MonthTotals]] = defaultdict(list)
    for totals in history:
        if not totals.is_partial:
            by_year[totals.month.year].append(totals)
    years = sorted(known for known, months in by_year.items() if len(months) >= MONTHS_FOR_A_YEAR)
    if not years or (year is not None and year not in years):
        return None
    chosen = years[-1] if year is None else year
    months = by_year[chosen]
    average = _average(entries, months)
    before = _average(entries, by_year[chosen - 1]) if chosen - 1 in years else {}
    finished = {totals.month for totals in months}
    here = [e for e in entries if Month.of(e.posted_on) in finished]
    lines = [
        _best_month(months),
        _biggest_slice(entries, months),
        _change(YearKind.WIN, average, before),
        _change(YearKind.CREPT_UP, average, before),
        _regular(here),
        _quiet_days(here, sum(month.days for month in finished)),
    ]
    return YearRecap(chosen, years, months, [line for line in lines if line])


def _line(kind: YearKind, template: str, *facts: Fact) -> YearLine:
    return YearLine(kind, to_segments(template, facts), list(facts))


def _money(name: str, cents: int, meaning: str) -> Fact:
    return Fact(name, FactKind.MONEY, cents, meaning)


def _total(entries: Sequence[Entry], months: Iterable[MonthTotals]) -> dict[str, int]:
    totals: dict[str, int] = defaultdict(int)
    for month in months:
        found = spent_by_category(entries, month.month.first, month.month.last)
        for category, cents in found.items():
            totals[category] += cents
    return totals


def _average(entries: Sequence[Entry], months: Sequence[MonthTotals]) -> dict[str, int]:
    return {name: cents // len(months) for name, cents in _total(entries, months).items()}


def _best_month(months: Sequence[MonthTotals]) -> YearLine | None:
    best = max(months, key=lambda totals: (totals.kept_cents, totals.month))
    if best.kept_cents <= 0:
        return None
    return _line(
        YearKind.BEST_MONTH,
        "{month} was your star. You kept {kept} of it!",
        Fact("month", FactKind.MONTH, str(best.month), "month with the most money kept"),
        _money("kept", best.kept_cents, "kept in that month"),
    )


def _biggest_slice(entries: Sequence[Entry], months: Sequence[MonthTotals]) -> YearLine | None:
    spent = {
        name: cents
        for name, cents in _total(entries, months).items()
        if cents > 0 and name != Category.UNCATEGORIZED
    }
    if not spent:
        return None
    category = max(spent, key=lambda name: (spent[name], name))
    return _line(
        YearKind.BIGGEST_SLICE,
        "{category} took the most, at {spent}. That is about {average} a month.",
        Fact("category", FactKind.CATEGORY, category, "category with the most spending"),
        _money("spent", spent[category], "spent on it in the year"),
        _money("average", spent[category] // len(months), "average for a month"),
    )


def _change(kind: YearKind, average: dict[str, int], before: dict[str, int]) -> YearLine | None:
    """The biggest change in a usual month, against the year before."""
    is_win = kind is YearKind.WIN
    found = []
    for category in average.keys() & before.keys():
        if category == Category.UNCATEGORIZED or (is_win and category in NOT_A_WIN):
            continue
        change = average[category] - before[category]
        change = -change if is_win else change
        if change >= NOTICEABLE_CENTS and change * 6 >= before[category]:
            found.append((change, category))
    if not found:
        return None
    change, category = max(found)
    template = (
        "{category} cost you {change} less a month than the year before. Look at you go!"
        if is_win
        else "{category} came to {change} more a month than the year before."
    )
    return _line(
        kind,
        template,
        Fact("category", FactKind.CATEGORY, category, "spending category"),
        _money("change", change, "difference in an average month"),
    )


def _regular(entries: Sequence[Entry]) -> YearLine | None:
    visits: dict[str, list[int]] = defaultdict(list)
    for entry in rejoin(entries):
        if entry.category in A_VISIT and entry.spent_cents > 0:
            visits[entry.merchant].append(entry.spent_cents)
    if not visits:
        return None
    count, spent, merchant = max((len(paid), sum(paid), shop) for shop, paid in visits.items())
    if count < VISITS_OF_A_REGULAR:
        return None
    return _line(
        YearKind.REGULAR,
        "{merchant} saw you {count} times, for {spent} in all. You two are basically family.",
        Fact("merchant", FactKind.MERCHANT, merchant, "shop visited most often"),
        Fact("count", FactKind.COUNT, count, "visits to the shop"),
        _money("spent", spent, "spent at the shop in the year"),
    )


def _quiet_days(entries: Sequence[Entry], days: int) -> YearLine | None:
    busy: set[date] = {e.posted_on for e in entries if e.is_spending and e.spent_cents > 0}
    quiet = days - len(busy)
    if quiet <= 0 or not busy:
        return None
    return _line(
        YearKind.QUIET_DAYS,
        "Your wallet had {days} completely off. That is a proper holiday.",
        Fact("days", FactKind.DAYS, quiet, "days without any spending"),
    )
