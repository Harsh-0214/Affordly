"""How one finished month went: what went well, what crept up, what to try next."""

from collections import defaultdict
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import date
from enum import StrEnum

from affordly.domain.categories import Category
from affordly.domain.facts import Fact, FactKind, Segment, to_segments
from affordly.domain.ledger import Entry, rejoin
from affordly.domain.periods import Month
from affordly.domain.spending import MonthTotals, spent_by_category
from affordly.domain.tip_words import suggestion

MONTHS_BEFORE = 3
NOTICEABLE_CENTS = 2_500
VISITS_OF_A_REGULAR = 4
QUIET_DAYS = 3

# Less of these is not a win: the rent moved to another day, or someone skipped the dentist.
NOT_A_WIN = frozenset(
    {
        Category.UNCATEGORIZED,
        Category.HOUSING,
        Category.HEALTH,
        Category.INSURANCE,
        Category.EDUCATION,
        Category.GIVING,
    }
)
# Only places where coming back often is something to smile about.
A_VISIT = frozenset({Category.DINING, Category.GROCERIES, Category.SHOPPING, Category.PERSONAL})


class RecapKind(StrEnum):
    WIN = "win"
    CREPT_UP = "crept_up"
    REGULAR = "regular"
    QUIET_DAYS = "quiet_days"


@dataclass(frozen=True)
class RecapLine:
    kind: RecapKind
    segments: list[Segment]
    facts: list[Fact]


@dataclass(frozen=True)
class Recap:
    totals: MonthTotals
    months: list[Month]
    """Every month that has a recap, oldest first."""
    lines: list[RecapLine]
    try_next: str
    """One small thing, in plain words without figures."""
    try_category: str | None


def month_recap(
    entries: Sequence[Entry], history: Iterable[MonthTotals], month: Month | None
) -> Recap | None:
    """The newest finished month unless another is asked for. None if that one is not finished."""
    finished = [totals for totals in history if not totals.is_partial]
    chosen = next((t for t in reversed(finished) if month in (None, t.month)), None)
    if chosen is None:
        return None
    earlier = [totals.month for totals in finished if totals.month < chosen.month][-MONTHS_BEFORE:]
    spent = spent_by_category(entries, chosen.month.first, chosen.month.last)
    usual = _usual(entries, earlier)
    crept = _biggest(
        {
            category: cents - usual.get(category, 0)
            for category, cents in spent.items()
            if category != Category.UNCATEGORIZED
        },
        usual,
    )
    saved = _biggest(
        {
            category: cents - max(spent.get(category, 0), 0)
            for category, cents in usual.items()
            if category not in NOT_A_WIN
        },
        usual,
    )
    here = [entry for entry in entries if Month.of(entry.posted_on) == chosen.month]
    lines = [
        _win(saved, spent) if earlier else None,
        _crept_up(crept, spent) if earlier else None,
        _regular(here),
        _quiet_days(here, chosen.month),
    ]
    category = crept if earlier and crept else _most_flexible(spent)
    return Recap(
        totals=chosen,
        months=[totals.month for totals in finished],
        lines=[line for line in lines if line],
        try_next=suggestion(category[0] if category else "", chosen.month, is_partial=False),
        try_category=category[0] if category else None,
    )


def _line(kind: RecapKind, template: str, *facts: Fact) -> RecapLine:
    return RecapLine(kind, to_segments(template, facts), list(facts))


def _money(name: str, cents: int, meaning: str) -> Fact:
    return Fact(name, FactKind.MONEY, cents, meaning)


def _category(category: str) -> Fact:
    return Fact("category", FactKind.CATEGORY, category, "spending category")


def _usual(entries: Sequence[Entry], months: Sequence[Month]) -> dict[str, int]:
    totals: dict[str, int] = defaultdict(int)
    for month in months:
        for category, cents in spent_by_category(entries, month.first, month.last).items():
            totals[category] += cents
    return {category: cents // len(months) for category, cents in totals.items()}


def _biggest(changes: dict[str, int], usual: dict[str, int]) -> tuple[str, int] | None:
    """Worth a mention: a fair amount of money, and a fair part of what is usual."""
    found = [
        (cents, category)
        for category, cents in changes.items()
        if cents >= NOTICEABLE_CENTS and cents * 6 >= usual.get(category, 0)
    ]
    if not found:
        return None
    cents, category = max(found)
    return category, cents


def _most_flexible(spent: dict[str, int]) -> tuple[str, int] | None:
    found = [(cents, name) for name, cents in spent.items() if name not in NOT_A_WIN and cents > 0]
    if not found:
        return None
    cents, category = max(found)
    return category, cents


def _win(saved: tuple[str, int] | None, spent: dict[str, int]) -> RecapLine | None:
    if saved is None:
        return None
    category, less = saved
    now = max(spent.get(category, 0), 0)
    facts = [_category(category), _money("less", less, "spent less than usual")]
    if now == 0:
        return _line(
            RecapKind.WIN, "Not a cent on {category}! You usually spend {less}. Take a bow.", *facts
        )
    return _line(
        RecapKind.WIN,
        "{category} came in {less} below your usual, at {now}. High five!",
        *facts,
        _money("now", now, "spent on the category in the month"),
    )


def _crept_up(crept: tuple[str, int] | None, spent: dict[str, int]) -> RecapLine | None:
    if crept is None:
        return None
    category, more = crept
    return _line(
        RecapKind.CREPT_UP,
        "{category} came to {now}. That is {more} more than your usual.",
        _category(category),
        _money("now", spent[category], "spent on the category in the month"),
        _money("more", more, "spent above usual"),
    )


def _regular(entries: Sequence[Entry]) -> RecapLine | None:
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
        RecapKind.REGULAR,
        "{merchant} saw you {count} times, for {spent} in all. They must know your name by now.",
        Fact("merchant", FactKind.MERCHANT, merchant, "shop visited most often"),
        Fact("count", FactKind.COUNT, count, "visits to the shop"),
        _money("spent", spent, "spent at the shop in the month"),
    )


def _quiet_days(entries: Sequence[Entry], month: Month) -> RecapLine | None:
    busy: set[date] = {e.posted_on for e in entries if e.is_spending and e.spent_cents > 0}
    quiet = month.days - len(busy)
    if quiet < QUIET_DAYS or not busy:
        return None
    return _line(
        RecapKind.QUIET_DAYS,
        "Your wallet had {days} completely off. It feels very rested.",
        Fact("days", FactKind.DAYS, quiet, "days without any spending"),
    )
