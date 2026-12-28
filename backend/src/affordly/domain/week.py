"""The last seven days in a minute: how they compare, and one thing worth doing about them."""

from collections import defaultdict
from collections.abc import Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from enum import StrEnum
from statistics import median_low

from affordly.domain.categories import Category
from affordly.domain.facts import Fact, FactKind, Segment, to_segments
from affordly.domain.ledger import Entry, rejoin
from affordly.domain.periods import Month
from affordly.domain.sides import Judge, Sides, well_spent
from affordly.domain.spending import STALE_ACCOUNT_DAYS, spent_by_category
from affordly.domain.tip_words import suggestion

WEEK = timedelta(days=7)
DAY = timedelta(days=1)
WEEKS_BEFORE = 8
WEEKS_NEEDED = 3
TOP_CATEGORIES = 4
# An account used this often in four weeks would show something in a week of its own.
IN_USE = 4
OLD_AFTER_DAYS = 10
NOTICEABLE_CENTS = 1_500
# Paid when they are due, so a week with the rent in it is not a wild week.
BILLS = frozenset({Category.HOUSING, Category.UTILITIES, Category.INSURANCE})


class ActionKind(StrEnum):
    IMPORT = "import"
    PAID_BACK = "paid_back"
    REFUND = "refund"
    SORT = "sort"
    LIMIT = "limit"
    TRIM = "trim"
    SAVE = "save"
    CARRY_ON = "carry_on"


@dataclass(frozen=True)
class Action:
    kind: ActionKind
    segments: list[Segment]
    facts: list[Fact]
    how: str
    """What to do about it, in plain words without figures."""
    category: str | None = None


@dataclass(frozen=True)
class CategoryWeek:
    category: str
    cents: int
    usual_cents: int


@dataclass(frozen=True)
class WeekInput:
    entries: Sequence[Entry]
    bill_merchants: Collection[str]
    """Shops that charge on a steady rhythm."""
    limits: Mapping[str, int]
    """The monthly amounts the person set themselves."""
    friends_who_paid: int
    """Money that came in and looks like a friend paying back."""
    goal: str | None
    as_of: date
    """The current day where the person is."""
    judge: Judge | None = None
    """What they said was worth it. Without it, nothing has a side."""
    refund_back: str | None = None
    """A shop whose refund looks like it has landed."""
    refund_late: str | None = None
    """A shop that is taking its time."""


@dataclass(frozen=True)
class Week:
    start: date
    end: date
    spent_cents: int
    """Without the bills."""
    usual_cents: int | None
    """None until there are a few weeks to compare with."""
    bills_cents: int
    days: list[int]
    """Spent on each day, from the start to the end."""
    categories: list[CategoryWeek]
    biggest: Entry | None
    sides: Sides
    """The everyday spending by what the person thinks of it."""
    action: Action


def weekly_check(data: WeekInput) -> Week | None:
    """The newest seven days that the statements cover. None means there are none yet."""
    entries = [entry for entry in data.entries if entry.posted_on <= data.as_of]
    if not entries:
        return None
    everyday = [entry for entry in entries if _is_everyday(entry, data.bill_merchants)]
    end = _covered_to(entries, everyday)
    start = end - WEEK + DAY
    here = [entry for entry in everyday if start <= entry.posted_on <= end]
    spent = sum(entry.spent_cents for entry in here)
    all_spent = sum(spent_by_category(entries, start, end).values())
    usual, usual_by_category = _usual(everyday, min(e.posted_on for e in entries), start)
    by_category = spent_by_category(here, start, end)
    ranked = sorted(by_category.items(), key=lambda pair: (-pair[1], pair[0]))
    categories = [
        CategoryWeek(name, cents, usual_by_category.get(name, 0))
        for name, cents in ranked
        if cents > 0
    ]
    by_day: dict[date, int] = defaultdict(int)
    for entry in here:
        by_day[entry.posted_on] += entry.spent_cents
    return Week(
        start=start,
        end=end,
        spent_cents=spent,
        usual_cents=usual,
        bills_cents=all_spent - spent,
        days=[by_day[start + n * DAY] for n in range(7)],
        categories=categories[:TOP_CATEGORIES],
        biggest=max(
            (entry for entry in rejoin(here) if entry.spent_cents > 0),
            key=lambda entry: (entry.spent_cents, entry.posted_on),
            default=None,
        ),
        sides=_sides(here, data.judge),
        action=_action(data, entries, here, categories, spent, usual, end),
    )


def _sides(here: Iterable[Entry], judge: Judge | None) -> Sides:
    sides = Sides()
    for entry in here:
        if judge and (side := judge.of(entry)):
            sides.add(side, entry.spent_cents)
    return sides


def _is_everyday(entry: Entry, bill_merchants: Collection[str]) -> bool:
    return (
        entry.is_spending and entry.category not in BILLS and entry.merchant not in bill_merchants
    )


def _covered_to(entries: Iterable[Entry], everyday: Iterable[Entry]) -> date:
    """The day up to which every account in daily use has a statement.

    With the chequing account but not the card, a week would look far too quiet.
    """
    newest = max(entry.posted_on for entry in entries)
    days: dict[str, list[date]] = defaultdict(list)
    for entry in everyday:
        days[entry.account_id].append(entry.posted_on)
    last_days = [
        max(used)
        for used in days.values()
        if sum(max(used) - day < 4 * WEEK for day in used) >= IN_USE
        and (newest - max(used)).days <= STALE_ACCOUNT_DAYS
    ]
    # A quiet day or two at the end of a statement says nothing about how far it goes.
    first_to_stop = min(last_days, default=newest)
    return newest if newest - first_to_stop < WEEK else first_to_stop


def _usual(
    everyday: Sequence[Entry], first_day: date, start: date
) -> tuple[int | None, dict[str, int]]:
    """The middle one of the weeks before, so that one big purchase does not shift it."""
    weeks = [
        spent_by_category(everyday, start - n * WEEK, start - (n - 1) * WEEK - DAY)
        for n in range(1, WEEKS_BEFORE + 1)
        if start - n * WEEK >= first_day
    ]
    if len(weeks) < WEEKS_NEEDED:
        return None, {}
    names = {name for week in weeks for name in week}
    return (
        max(median_low([sum(week.values()) for week in weeks]), 0),
        {name: max(median_low([week.get(name, 0) for week in weeks]), 0) for name in names},
    )


def _money(name: str, cents: int, meaning: str) -> Fact:
    return Fact(name, FactKind.MONEY, cents, meaning)


def _act(
    kind: ActionKind, template: str, how: str, *facts: Fact, category: str | None = None
) -> Action:
    return Action(kind, to_segments(template, facts), list(facts), how, category)


def _action(
    data: WeekInput,
    entries: Sequence[Entry],
    here: Sequence[Entry],
    categories: Sequence[CategoryWeek],
    spent: int,
    usual: int | None,
    end: date,
) -> Action:
    """One thing only. What makes the figures right comes before what to do about them."""
    if (data.as_of - end).days > OLD_AFTER_DAYS:
        return _act(
            ActionKind.IMPORT,
            "Your statements stop at {last}.",
            "Drop in the newest ones, so we are talking about this week and not ancient history.",
            Fact("last", FactKind.DATE, end.isoformat(), "last day the statements cover"),
        )
    if data.friends_who_paid:
        return _act(
            ActionKind.PAID_BACK,
            "It looks like a friend paid you back.",
            "Check it off, so your own money does not count as a raise.",
        )
    if refund := _refund(data):
        return refund
    unsorted = {entry.merchant for entry in here if entry.category == Category.UNCATEGORIZED}
    if unsorted:
        return _act(
            ActionKind.SORT,
            "This week has {shops} we do not know yet.",
            "Tell us what you bought there, and we will remember it for next time.",
            Fact("shops", FactKind.SHOPS, len(unsorted), "shops without a category this week"),
        )
    return _over_limit(data, entries, end) or _about_spending(
        data, here, categories, spent, usual, end
    )


def _refund(data: WeekInput) -> Action | None:
    if data.refund_back:
        return _act(
            ActionKind.REFUND,
            "Money is back! It looks like the refund from {merchant} landed.",
            "Check it off, so it comes off what you spent.",
            Fact("merchant", FactKind.MERCHANT, data.refund_back, "shop that paid back"),
        )
    if data.refund_late:
        return _act(
            ActionKind.REFUND,
            "{merchant} still has your money.",
            "Two weeks is plenty. Give them a nudge, and have your receipt ready.",
            Fact("merchant", FactKind.MERCHANT, data.refund_late, "shop that owes a refund"),
        )
    return None


def _over_limit(data: WeekInput, entries: Sequence[Entry], end: date) -> Action | None:
    month = Month.of(end)
    so_far = spent_by_category(entries, month.first, end)
    over = [
        (so_far.get(name, 0) - limit, name)
        for name, limit in data.limits.items()
        if so_far.get(name, 0) > limit
    ]
    if not over:
        return None
    cents, category = max(over)
    return _act(
        ActionKind.LIMIT,
        "{category} is {over} past the limit you set for the month.",
        suggestion(category, month, is_partial=False),
        Fact("category", FactKind.CATEGORY, category, "category over its limit"),
        _money("over", cents, "over the monthly limit so far"),
        category=category,
    )


def _about_spending(
    data: WeekInput,
    here: Sequence[Entry],
    categories: Sequence[CategoryWeek],
    spent: int,
    usual: int | None,
    end: date,
) -> Action:
    if usual is None:
        return _act(
            ActionKind.CARRY_ON,
            "This is one of your first weeks here.",
            "Keep the statements coming. A few more weeks, and we can tell you what is usual"
            " for you.",
        )
    # More of what they love is not a problem to fix.
    praised = well_spent(here, data.judge) if data.judge else frozenset()
    not_praised = [found for found in categories if found.category not in praised]
    jumped = max(not_praised, key=lambda c: c.cents - c.usual_cents, default=None)
    if spent - usual >= NOTICEABLE_CENTS and jumped:
        more = jumped.cents - jumped.usual_cents
        if more >= NOTICEABLE_CENTS:
            return _act(
                ActionKind.TRIM,
                "{category} came to {now}, which is {more} more than in a usual week.",
                suggestion(jumped.category, Month.of(end), is_partial=False),
                Fact("category", FactKind.CATEGORY, jumped.category, "category that went up most"),
                _money("now", jumped.cents, "spent on the category this week"),
                _money("more", more, "more than in a usual week"),
                category=jumped.category,
            )
    less = usual - spent
    if less >= NOTICEABLE_CENTS:
        facts = [_money("less", less, "less than in a usual week")]
        if data.goal:
            return _act(
                ActionKind.SAVE,
                "You spent {less} less than in a usual week. {goal} would love to have it.",
                "Move it over today, before it finds something else to do.",
                *facts,
                Fact("goal", FactKind.TEXT, data.goal, "goal that is not finished yet"),
            )
        return _act(
            ActionKind.SAVE,
            "You spent {less} less than in a usual week. Look at you!",
            "Give that money a job. A small goal will do.",
            *facts,
        )
    return _act(
        ActionKind.CARRY_ON,
        "Nothing needs fixing. This was a usual week for you.",
        "Go do something nice that costs nothing.",
    )
