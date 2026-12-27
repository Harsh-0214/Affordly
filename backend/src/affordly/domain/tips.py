"""Short tips from a person's own numbers. Each tip is a template with fact references."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from enum import StrEnum

from affordly.domain.categories import Category
from affordly.domain.facts import Fact, FactKind, Segment, to_segments
from affordly.domain.gaps import Gap
from affordly.domain.goals import Goal, GoalStatus, project_goal
from affordly.domain.ledger import Entry
from affordly.domain.recurring import RecurringCharge
from affordly.domain.spending import CategoryChange, MonthComparison

# Of each sort: things to watch, and next steps.
MAX_TIPS = 3
STALE_BALANCE_DAYS = 35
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
    DOUBLE_CHARGE = "double_charge"
    BIG_PURCHASE = "big_purchase"
    MISSING_STATEMENT = "missing_statement"
    SORT = "sort"
    OLD_BALANCE = "old_balance"


WARNINGS = frozenset(
    {
        TipKind.OVERSPENDING,
        TipKind.PRICE_RISE,
        TipKind.GOAL_BEHIND,
        TipKind.CATEGORY_RISE,
        TipKind.DOUBLE_CHARGE,
        TipKind.BIG_PURCHASE,
        TipKind.MISSING_STATEMENT,
    }
)


@dataclass(frozen=True)
class Tip:
    kind: TipKind
    segments: list[Segment]
    facts: list[Fact]

    @property
    def is_warning(self) -> bool:
        return self.kind in WARNINGS


@dataclass(frozen=True)
class TipInput:
    comparison: MonthComparison
    typical: Mapping[str, int]
    recurring: Sequence[RecurringCharge]
    income_cents: int | None
    goals: Sequence[Goal]
    as_of: date
    wasted_monthly_cents: int = 0
    unsorted_count: int = 0
    double_charge: Entry | None = None
    big_purchase: Entry | None = None
    missing: tuple[str, Gap] | None = None
    """An account with a hole in it."""
    oldest_balance: tuple[str, date] | None = None


def find_tips(data: TipInput) -> list[Tip]:
    """What to watch, then what to do next. The most useful first, and few enough to get read."""
    found = (
        _double_charge(data),
        _overspending(data),
        _missing_statement(data),
        _sort(data),
        _old_balance(data),
        _waste(data) or _fees(data),
        _price_rise(data),
        _big_purchase(data),
        _goal_behind(data),
        _category_rise(data),
        _subscriptions(data),
        _start_a_goal(data),
    )
    tips = [tip for tip in found if tip]
    return [
        *[tip for tip in tips if tip.is_warning][:MAX_TIPS],
        *[tip for tip in tips if not tip.is_warning][:MAX_TIPS],
    ]


def _tip(kind: TipKind, template: str, *facts: Fact) -> Tip:
    return Tip(kind, to_segments(template, facts), list(facts))


def _money(name: str, cents: int, meaning: str) -> Fact:
    return Fact(name, FactKind.MONEY, cents, meaning)


def _merchant(entry: Entry) -> Fact:
    return Fact("merchant", FactKind.MERCHANT, entry.merchant, "shop")


def _date(name: str, day: date, meaning: str) -> Fact:
    return Fact(name, FactKind.DATE, day.isoformat(), meaning)


def _double_charge(data: TipInput) -> Tip | None:
    if data.double_charge is None:
        return None
    return _tip(
        TipKind.DOUBLE_CHARGE,
        "{merchant} charged you {amount} twice around {day}. If you only bought once, ask them or"
        " your bank for the money back.",
        _merchant(data.double_charge),
        _money("amount", data.double_charge.spent_cents, "amount charged each time"),
        _date("day", data.double_charge.posted_on, "day of the second charge"),
    )


def _big_purchase(data: TipInput) -> Tip | None:
    if data.big_purchase is None:
        return None
    return _tip(
        TipKind.BIG_PURCHASE,
        "{amount} went to {merchant} on {day}. That is far above your usual purchase, from a"
        " place you had not used before. Make sure you know it.",
        _money("amount", data.big_purchase.spent_cents, "amount of the purchase"),
        _merchant(data.big_purchase),
        _date("day", data.big_purchase.posted_on, "day of the purchase"),
    )


def _missing_statement(data: TipInput) -> Tip | None:
    if data.missing is None:
        return None
    account, gap = data.missing
    return _tip(
        TipKind.MISSING_STATEMENT,
        "{account} has nothing from {start} to {end}. You may have missed a statement, so totals"
        " for that time could be too low.",
        Fact("account", FactKind.TEXT, account, "name of the account"),
        _date("start", gap.first_day, "first day without transactions"),
        _date("end", gap.last_day, "last day without transactions"),
    )


def _sort(data: TipInput) -> Tip | None:
    if data.unsorted_count == 0:
        return None
    return _tip(
        TipKind.SORT,
        "{count} still to sort. Tell us once for each shop and we will remember.",
        Fact("count", FactKind.PURCHASES, data.unsorted_count, "purchases without a category"),
    )


def _old_balance(data: TipInput) -> Tip | None:
    if data.oldest_balance is None:
        return None
    account, day = data.oldest_balance
    if (data.as_of - day).days < STALE_BALANCE_DAYS:
        return None
    return _tip(
        TipKind.OLD_BALANCE,
        "The balance for {account} is from {day}. Update it so your totals are right.",
        Fact("account", FactKind.TEXT, account, "name of the account"),
        _date("day", day, "day the balance was last updated"),
    )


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
