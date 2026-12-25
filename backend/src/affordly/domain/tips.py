"""Short tips from a person's own numbers. Each tip is a template with fact references."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from enum import StrEnum

from affordly.domain.categories import Category
from affordly.domain.facts import Fact, FactKind, Segment, to_segments
from affordly.domain.goals import Goal, GoalStatus, project_goal
from affordly.domain.recurring import RecurringCharge
from affordly.domain.spending import CategoryChange, MonthComparison

MAX_TIPS = 3
NOTICEABLE_RISE_CENTS = 4_000
NOTICEABLE_FEES_CENTS = 500
NOTICEABLE_WASTE_CENTS = 2_000


class TipKind(StrEnum):
    OVERSPENDING = "overspending"
    WASTE = "waste"
    FEES = "fees"
    PRICE_RISE = "price_rise"
    GOAL_BEHIND = "goal_behind"
    CATEGORY_RISE = "category_rise"
    SUBSCRIPTIONS = "subscriptions"
    START_A_GOAL = "start_a_goal"


@dataclass(frozen=True)
class Tip:
    kind: TipKind
    segments: list[Segment]
    facts: list[Fact]


@dataclass(frozen=True)
class TipInput:
    comparison: MonthComparison
    typical: Mapping[str, int]
    recurring: Sequence[RecurringCharge]
    income_cents: int | None
    goals: Sequence[Goal]
    as_of: date
    wasted_monthly_cents: int = 0


def find_tips(data: TipInput) -> list[Tip]:
    """The most useful tips first, and only a few, so they get read."""
    found = (
        _overspending(data),
        _waste(data) or _fees(data),
        _price_rise(data),
        _goal_behind(data),
        _category_rise(data),
        _subscriptions(data),
        _start_a_goal(data),
    )
    return [tip for tip in found if tip][:MAX_TIPS]


def _tip(kind: TipKind, template: str, *facts: Fact) -> Tip:
    return Tip(kind, to_segments(template, facts), list(facts))


def _money(name: str, cents: int, meaning: str) -> Fact:
    return Fact(name, FactKind.MONEY, cents, meaning)


def _left_over(data: TipInput) -> int | None:
    if data.income_cents is None:
        return None
    return data.income_cents - sum(data.typical.values())


def _overspending(data: TipInput) -> Tip | None:
    left = _left_over(data)
    if left is None or left >= 0:
        return None
    return _tip(
        TipKind.OVERSPENDING,
        "You usually spend {short} a month more than you bring in. Lowering a target or two in"
        " your budget is the place to start.",
        _money("short", -left, "monthly spending above pay"),
    )


def _waste(data: TipInput) -> Tip | None:
    wasted = data.wasted_monthly_cents
    if wasted < NOTICEABLE_WASTE_CENTS:
        return None
    return _tip(
        TipKind.WASTE,
        "About {wasted} a month, or {yearly} a year, goes to things that give you little back,"
        " such as fees and delivery apps.",
        _money("wasted", wasted, "monthly spending that gives little back"),
        _money("yearly", wasted * 12, "yearly spending that gives little back"),
    )


def _fees(data: TipInput) -> Tip | None:
    fees = data.typical.get(Category.FEES, 0)
    if fees < NOTICEABLE_FEES_CENTS:
        return None
    return _tip(
        TipKind.FEES,
        "Bank fees and interest cost you about {fees} a month, or {yearly} a year. Ask your bank"
        " for a no-fee account, and pay cards in full when you can.",
        _money("fees", fees, "monthly bank fees and interest"),
        _money("yearly", fees * 12, "yearly bank fees and interest"),
    )


def _price_rise(data: TipInput) -> Tip | None:
    risen = [charge for charge in data.recurring if charge.is_active and charge.increase_cents > 0]
    if not risen:
        return None
    charge = max(risen, key=lambda c: c.increase_cents)
    return _tip(
        TipKind.PRICE_RISE,
        "{merchant} now costs {increase} more each time, at {latest}. Check that it is still worth"
        " it, or ask for a better price.",
        Fact("merchant", FactKind.MERCHANT, charge.merchant, "merchant that raised its price"),
        _money("increase", charge.increase_cents, "price increase"),
        _money("latest", charge.latest_cents, "latest price"),
    )


def _goal_behind(data: TipInput) -> Tip | None:
    for goal in data.goals:
        projection = project_goal(goal, data.as_of)
        required = projection.required_monthly_cents
        if projection.status in {GoalStatus.BEHIND, GoalStatus.NO_PLAN} and required:
            return _tip(
                TipKind.GOAL_BEHIND,
                "{goal} needs {required} a month to be ready on time. You have planned {planned}.",
                Fact("goal", FactKind.TEXT, goal.name, "name of the goal"),
                _money("required", required, "monthly amount that meets the deadline"),
                _money("planned", goal.monthly_cents, "monthly amount planned now"),
            )
    return None


def _category_rise(data: TipInput) -> Tip | None:
    if not data.comparison.has_previous:
        return None

    def is_noticeable(change: CategoryChange) -> bool:
        return (
            change.category != Category.UNCATEGORIZED
            and change.change_cents >= NOTICEABLE_RISE_CENTS
            and change.change_cents * 4 >= change.previous_cents
        )

    risen = [change for change in data.comparison.categories if is_noticeable(change)]
    if not risen:
        return None
    change = max(risen, key=lambda c: c.change_cents)
    return _tip(
        TipKind.CATEGORY_RISE,
        "{category} is up {rise} from the same days last month. If that was not planned, it is the"
        " first place to look."
        if data.comparison.is_partial
        else "{category} was up {rise} from the month before. If that was not planned, it is the"
        " first place to look.",
        Fact("category", FactKind.CATEGORY, change.category, "spending category"),
        _money("rise", change.change_cents, "increase in the category"),
    )


def _subscriptions(data: TipInput) -> Tip | None:
    active = [
        charge
        for charge in data.recurring
        if charge.is_active and charge.category == Category.SUBSCRIPTIONS
    ]
    if len(active) < 2:
        return None
    monthly = sum(charge.monthly_cents for charge in active)
    return _tip(
        TipKind.SUBSCRIPTIONS,
        "Your subscriptions add up to {monthly} a month, or {yearly} a year. Drop one you rarely"
        " use and that money is yours every month.",
        _money("monthly", monthly, "monthly subscriptions"),
        _money("yearly", monthly * 12, "yearly subscriptions"),
    )


def _start_a_goal(data: TipInput) -> Tip | None:
    left = _left_over(data)
    if data.goals or left is None or left <= 0:
        return None
    return _tip(
        TipKind.START_A_GOAL,
        "You usually have about {left} left over each month. Give it a job by starting a savings"
        " goal.",
        _money("left", left, "money left over each month"),
    )
