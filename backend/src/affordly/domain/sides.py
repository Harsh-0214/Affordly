"""Good buys and regrets: which side every purchase is on, and where the regrets come from.

Only the person can say what was worth it. An answer about one purchase wins, then what they said
about the shop. Needs are never a regret unless they say so, and the rest is simply not rated yet.
"""

from collections import defaultdict
from collections.abc import Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import Decimal
from enum import StrEnum

from affordly.domain.categories import NOT_SPENDING, Category
from affordly.domain.facts import Fact, FactKind, Segment, to_segments
from affordly.domain.goals import Goal
from affordly.domain.ledger import Entry, rejoin
from affordly.domain.money import round_cents
from affordly.domain.periods import DAYS_PER_MONTH, Month
from affordly.domain.tip_words import suggestion
from affordly.domain.worth import GoalBoost, Opinion, goal_boost

WINDOW = timedelta(days=90)
MONTH = timedelta(days=30)
SHORTEST_WINDOW_DAYS = 30
MOST_PATTERNS = 4
TOP_REGRETS = 5
# Fewer purchases than this can line up by chance.
ENOUGH = 4
AFTER_PAY = timedelta(days=3)
SMALL_CENTS = 2_000
FRIDAY = 4
NOTICEABLE_CENTS = 1_500
DAYS_TO_CHEER = 7


class Side(StrEnum):
    NEED = "need"
    GOOD = "good"
    BAD = "bad"
    OPEN = "open"
    """Something they wanted, and have not rated."""


_FROM_SHOP = {Opinion.KEEP: Side.GOOD, Opinion.CUT: Side.BAD}


@dataclass(frozen=True)
class Judge:
    """What the person told us, which is all it takes to pick a side."""

    opinions: Mapping[str, Opinion]
    needs: Collection[str]

    def side(self, merchant: str, category: str, verdict: str | None) -> Side | None:
        """None for money that was not spent."""
        if category in NOT_SPENDING:
            return None
        if verdict:
            return Side(verdict)
        if opinion := self.opinions.get(merchant):
            return _FROM_SHOP[opinion]
        # An unsorted shop counts as a need in a budget, to be safe. Here that would hide it.
        if category in self.needs and category != Category.UNCATEGORIZED:
            return Side.NEED
        return Side.OPEN

    def of(self, entry: Entry) -> Side | None:
        return self.side(entry.merchant, entry.category, entry.verdict)


@dataclass
class Sides:
    """Spent on each side. A refund lowers the side that its purchase was on."""

    need_cents: int = 0
    good_cents: int = 0
    bad_cents: int = 0
    open_cents: int = 0

    def add(self, side: Side, cents: int) -> None:
        name = f"{side}_cents"
        setattr(self, name, getattr(self, name) + cents)


@dataclass
class MonthSides:
    month: Month
    total: Sides = field(default_factory=Sides)
    categories: dict[str, Sides] = field(default_factory=lambda: defaultdict(Sides))


class PatternKind(StrEnum):
    BIG_ONE = "big_one"
    SHOP = "shop"
    CATEGORY = "category"
    AFTER_PAY = "after_pay"
    WEEKEND = "weekend"
    SMALL = "small"
    LESS = "less"
    MORE = "more"


@dataclass(frozen=True)
class Pattern:
    kind: PatternKind
    segments: list[Segment]
    facts: list[Fact]
    how: str
    """What could help, in plain words without figures."""
    merchant: str | None = None
    category: str | None = None


@dataclass(frozen=True)
class Regret:
    """One shop the person was not happy about."""

    merchant: str
    category: str
    times: int
    cents: int


@dataclass(frozen=True)
class Report:
    months: list[MonthSides]
    patterns: list[Pattern]
    regrets: list[Regret]
    monthly_bad_cents: int
    """Regrets in a usual month."""
    days_clear: int | None
    """Days since the last regret. None before the first one."""
    boost: GoalBoost | None


def look_back(
    entries: Sequence[Entry], judge: Judge, goals: Iterable[Goal] = (), months: int = 12
) -> Report:
    """Everything that follows from the answers so far, over the last three months of statements."""
    if not entries:
        return Report([], [], [], 0, None, None)
    newest = max(entry.posted_on for entry in entries)
    first = min(entry.posted_on for entry in entries)
    all_bad = [
        entry for entry in rejoin(entries) if entry.spent_cents > 0 and judge.of(entry) is Side.BAD
    ]
    bad = [entry for entry in all_bad if entry.posted_on > newest - WINDOW]
    days = min(max((newest - first).days + 1, SHORTEST_WINDOW_DAYS), WINDOW.days)
    monthly = round_cents(sum(entry.spent_cents for entry in bad) * DAYS_PER_MONTH / Decimal(days))
    last = max((entry.posted_on for entry in all_bad), default=None)
    return Report(
        months=_by_month(entries, judge)[-months:],
        patterns=_patterns(bad, entries, newest),
        regrets=_regrets(bad)[:TOP_REGRETS],
        monthly_bad_cents=monthly,
        days_clear=(newest - last).days if last else None,
        boost=goal_boost(goals, monthly) if monthly else None,
    )


def _by_month(entries: Iterable[Entry], judge: Judge) -> list[MonthSides]:
    found: dict[Month, MonthSides] = {}
    for entry in entries:
        side = judge.of(entry)
        if side is None:
            continue
        month = Month.of(entry.posted_on)
        sides = found.setdefault(month, MonthSides(month))
        sides.total.add(side, entry.spent_cents)
        sides.categories[entry.category].add(side, entry.spent_cents)
    return [found[month] for month in sorted(found)]


def _regrets(bad: Iterable[Entry]) -> list[Regret]:
    shops: dict[str, list[Entry]] = defaultdict(list)
    for entry in bad:
        shops[entry.merchant].append(entry)
    found = [
        Regret(
            merchant=merchant,
            category=max(visits, key=lambda entry: entry.posted_on).category,
            times=len(visits),
            cents=sum(entry.spent_cents for entry in visits),
        )
        for merchant, visits in shops.items()
    ]
    return sorted(found, key=lambda regret: (-regret.cents, regret.merchant))


def _money(name: str, cents: int, meaning: str) -> Fact:
    return Fact(name, FactKind.MONEY, cents, meaning)


def _count(value: int, meaning: str) -> Fact:
    return Fact("count", FactKind.COUNT, value, meaning)


def _pattern(
    kind: PatternKind,
    template: str,
    how: str,
    *facts: Fact,
    merchant: str | None = None,
    category: str | None = None,
) -> Pattern:
    return Pattern(kind, to_segments(template, facts), list(facts), how, merchant, category)


def _patterns(bad: Sequence[Entry], entries: Sequence[Entry], newest: date) -> list[Pattern]:
    """The clearest first. Each needs enough behind it to be more than a coincidence."""
    if not bad:
        return []
    total = sum(entry.spent_cents for entry in bad)
    found = (
        _big_one(bad, total),
        _where(bad, total, newest),
        _after_pay(bad, entries, total),
        _weekend(bad),
        _small(bad),
        _change(bad, entries, newest),
    )
    return [pattern for pattern in found if pattern][:MOST_PATTERNS]


def _big_one(bad: Sequence[Entry], total: int) -> Pattern | None:
    biggest = max(bad, key=lambda entry: (entry.spent_cents, entry.posted_on))
    if len(bad) < 2 or biggest.spent_cents * 2 < total:
        return None
    return _pattern(
        PatternKind.BIG_ONE,
        "One purchase made up most of it: {amount} at {merchant}.",
        "For the big ones, sleep on it first. If you still want it in the morning, it was probably"
        " a good idea.",
        _money("amount", biggest.spent_cents, "biggest regret"),
        Fact("merchant", FactKind.MERCHANT, biggest.merchant, "shop"),
        merchant=biggest.merchant,
        category=biggest.category,
    )


def _where(bad: Sequence[Entry], total: int, newest: date) -> Pattern | None:
    top = _regrets(bad)[0]
    month = Month.of(newest)
    if top.times > 1 and top.cents * 5 >= total * 2:
        return _pattern(
            PatternKind.SHOP,
            "{merchant} comes up the most: {amount} over {count} visits.",
            suggestion(top.category, month, is_partial=False),
            Fact("merchant", FactKind.MERCHANT, top.merchant, "shop with the most regrets"),
            _money("amount", top.cents, "regretted there"),
            _count(top.times, "regretted visits"),
            merchant=top.merchant,
            category=top.category,
        )
    by_category: dict[str, list[int]] = defaultdict(list)
    for entry in bad:
        by_category[entry.category].append(entry.spent_cents)
    category, amounts = max(by_category.items(), key=lambda pair: (sum(pair[1]), pair[0]))
    if len(amounts) < 2 or sum(amounts) * 5 < total * 2:
        return None
    return _pattern(
        PatternKind.CATEGORY,
        "{category} is where most of it goes: {amount} over {count} purchases.",
        suggestion(category, month, is_partial=False),
        Fact("category", FactKind.CATEGORY, category, "category with the most regrets"),
        _money("amount", sum(amounts), "regretted in it"),
        _count(len(amounts), "regretted purchases"),
        category=category,
    )


def _after_pay(bad: Sequence[Entry], entries: Iterable[Entry], total: int) -> Pattern | None:
    paydays = {entry.posted_on for entry in entries if entry.category == Category.PAY}
    close = [
        (entry, max(before))
        for entry in bad
        if (before := [day for day in paydays if day <= entry.posted_on <= day + AFTER_PAY])
    ]
    cents = sum(entry.spent_cents for entry, _ in close)
    if len(close) < ENOUGH or len({payday for _, payday in close}) < 2 or cents * 2 < total:
        return None
    return _pattern(
        PatternKind.AFTER_PAY,
        "Payday is party day: {amount} of it went within {days} of getting paid.",
        "Send some to savings the morning your pay lands. What is not there cannot wander off.",
        _money("amount", cents, "regretted right after payday"),
        Fact("days", FactKind.DAYS, AFTER_PAY.days, "days after payday"),
    )


def _weekend(bad: Sequence[Entry]) -> Pattern | None:
    late = [entry for entry in bad if entry.posted_on.weekday() >= FRIDAY]
    # Three days of seven, so well over that before it says anything.
    if len(bad) < ENOUGH + 1 or len(late) * 10 < len(bad) * 7:
        return None
    return _pattern(
        PatternKind.WEEKEND,
        "Weekends are when it happens: {count} of {all} were from Friday to Sunday.",
        "Pick your weekend fun on Thursday, with a number in mind. Plans beat impulses.",
        _count(len(late), "regrets from Friday to Sunday"),
        Fact("all", FactKind.COUNT, len(bad), "all regrets"),
    )


def _small(bad: Sequence[Entry]) -> Pattern | None:
    small = [entry for entry in bad if entry.spent_cents <= SMALL_CENTS]
    if len(small) < ENOUGH + 1 or len(small) * 2 < len(bad):
        return None
    return _pattern(
        PatternKind.SMALL,
        "It is mostly the little ones: {count} purchases of {small} or less came to {amount}.",
        "Before a small one, count to ten and ask if you will remember it tomorrow.",
        _count(len(small), "small regrets"),
        _money("small", SMALL_CENTS, "what counts as small"),
        _money("amount", sum(entry.spent_cents for entry in small), "small regrets together"),
    )


def _change(bad: Sequence[Entry], entries: Iterable[Entry], newest: date) -> Pattern | None:
    if min(entry.posted_on for entry in entries) > newest - 2 * MONTH + timedelta(days=1):
        return None
    lately = sum(e.spent_cents for e in bad if e.posted_on > newest - MONTH)
    before = sum(e.spent_cents for e in bad if newest - 2 * MONTH < e.posted_on <= newest - MONTH)
    change = lately - before
    if abs(change) < NOTICEABLE_CENTS or not before:
        return None
    if change < 0:
        return _pattern(
            PatternKind.LESS,
            "It is getting better! {less} less lately than in the month before.",
            "Whatever you are doing, keep doing it.",
            _money("less", -change, "fewer regrets than the month before"),
        )
    return _pattern(
        PatternKind.MORE,
        "It crept up: {more} more lately than in the month before.",
        "It happens. Pick one shop from the list and give it a week off.",
        _money("more", change, "more regrets than the month before"),
    )


def well_spent(entries: Iterable[Entry], judge: Judge) -> frozenset[str]:
    """Categories a person said were mostly worth it. No warning is due when those go up."""
    wants: dict[str, Sides] = defaultdict(Sides)
    for entry in entries:
        if side := judge.of(entry):
            wants[entry.category].add(side, entry.spent_cents)
    return frozenset(
        category
        for category, sides in wants.items()
        if sides.good_cents > sides.need_cents + sides.bad_cents + sides.open_cents
    )
