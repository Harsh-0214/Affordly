"""Short tips from a person's own numbers. Each tip is a template with fact references."""

from calendar import month_name
from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from enum import StrEnum

from affordly.domain.categories import Category
from affordly.domain.facts import Fact, FactKind, Segment, to_segments
from affordly.domain.gaps import Gap
from affordly.domain.goals import Goal, GoalStatus, project_goal
from affordly.domain.ledger import Entry
from affordly.domain.recurring import RecurringCharge
from affordly.domain.spending import CategoryChange, MonthComparison, MonthGrid
from affordly.domain.tip_words import more_than_before, suggestion

# Of each sort: things to watch, and next steps.
MAX_TIPS = 3
STALE_BALANCE_DAYS = 35
NOTICEABLE_RISE_CENTS = 4_000
NOTICEABLE_FEES_CENTS = 500
NOTICEABLE_WASTE_CENTS = 2_000
MONTHS_FOR_A_RECORD = 3
NEAR_LIMIT_PERCENT = 80


class TipKind(StrEnum):
    OVER_LIMIT = "over_limit"
    NEAR_LIMIT = "near_limit"
    OVERSPENDING = "overspending"
    WASTE = "waste"
    FEES = "fees"
    PRICE_RISE = "price_rise"
    GOAL_BEHIND = "goal_behind"
    CATEGORY_RISE = "category_rise"
    CATEGORY_RECORD = "category_record"
    SUBSCRIPTIONS = "subscriptions"
    START_A_GOAL = "start_a_goal"
    DOUBLE_CHARGE = "double_charge"
    BIG_PURCHASE = "big_purchase"
    MISSING_STATEMENT = "missing_statement"
    SORT = "sort"
    OLD_BALANCE = "old_balance"


WARNINGS = frozenset(
    {
        TipKind.OVER_LIMIT,
        TipKind.NEAR_LIMIT,
        TipKind.OVERSPENDING,
        TipKind.PRICE_RISE,
        TipKind.GOAL_BEHIND,
        TipKind.CATEGORY_RISE,
        TipKind.CATEGORY_RECORD,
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
    suggestion: str
    """One small thing to try, in plain words without figures."""

    @property
    def is_warning(self) -> bool:
        return self.kind in WARNINGS


@dataclass(frozen=True)
class Limit:
    """What someone wants to stay under in a month, and how far along they are."""

    category: str
    limit_cents: int
    spent_cents: int


@dataclass(frozen=True)
class TipInput:
    comparison: MonthComparison
    grid: MonthGrid
    typical: Mapping[str, int]
    recurring: Sequence[RecurringCharge]
    income_cents: int | None
    goals: Sequence[Goal]
    as_of: date
    wasted_monthly_cents: int = 0
    unsorted_shops: int = 0
    limits: Sequence[Limit] = ()
    """Only for the newest month. An older one cannot be helped any more."""
    double_charge: Entry | None = None
    big_purchase: Entry | None = None
    missing: tuple[str, Gap] | None = None
    """An account with a hole in it."""
    oldest_balance: tuple[str, date] | None = None
    well_spent: Collection[str] = ()
    """Categories the person said were mostly worth it. More of those is no reason to worry."""


def find_tips(data: TipInput) -> list[Tip]:
    """What to watch, then what to do next. The most useful first, and few enough to get read."""
    found = (
        _over_limit(data),
        _near_limit(data),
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
        _category_record(data),
        _subscriptions(data),
        _start_a_goal(data),
    )
    tips = [tip for tip in found if tip]
    return [
        *[tip for tip in tips if tip.is_warning][:MAX_TIPS],
        *[tip for tip in tips if not tip.is_warning][:MAX_TIPS],
    ]


def _tip(kind: TipKind, template: str, suggestion: str, *facts: Fact) -> Tip:
    return Tip(kind, to_segments(template, facts), list(facts), suggestion)


def _money(name: str, cents: int, meaning: str) -> Fact:
    return Fact(name, FactKind.MONEY, cents, meaning)


def _merchant(entry: Entry) -> Fact:
    return Fact("merchant", FactKind.MERCHANT, entry.merchant, "shop")


def _date(name: str, day: date, meaning: str) -> Fact:
    return Fact(name, FactKind.DATE, day.isoformat(), meaning)


def _over_limit(data: TipInput) -> Tip | None:
    over = [limit for limit in data.limits if limit.spent_cents > limit.limit_cents]
    if not over:
        return None
    limit = max(over, key=lambda found: found.spent_cents - found.limit_cents)
    return _tip(
        TipKind.OVER_LIMIT,
        "{category} went {over} past the {limit} limit you set.",
        "No lecture from us. You can pause it here and still win the rest of the month, or raise"
        " the limit if it was too tight.",
        Fact("category", FactKind.CATEGORY, limit.category, "category with a limit"),
        _money("over", limit.spent_cents - limit.limit_cents, "spent above the limit"),
        _money("limit", limit.limit_cents, "limit for the month"),
    )


def _near_limit(data: TipInput) -> Tip | None:
    near = [
        limit
        for limit in data.limits
        if 0 < limit.spent_cents <= limit.limit_cents
        and limit.spent_cents * 100 >= limit.limit_cents * NEAR_LIMIT_PERCENT
    ]
    days = data.comparison.month.days - data.comparison.through_day
    if not near or days == 0:
        return None
    limit = min(near, key=lambda found: found.limit_cents - found.spent_cents)
    return _tip(
        TipKind.NEAR_LIMIT,
        "{category} is at {spent} of the {limit} limit you set, with {days} to go.",
        "You are still under it. Go easy until the month turns over and this one is a win!",
        Fact("category", FactKind.CATEGORY, limit.category, "category with a limit"),
        _money("spent", limit.spent_cents, "spent so far this month"),
        _money("limit", limit.limit_cents, "limit for the month"),
        Fact("days", FactKind.DAYS, days, "days left in the month"),
    )


def _double_charge(data: TipInput) -> Tip | None:
    if data.double_charge is None:
        return None
    return _tip(
        TipKind.DOUBLE_CHARGE,
        "Hmm, {merchant} charged you {amount} twice around {day}.",
        "Only bought it once? Ask them or your bank for your money back. We are on your side here.",
        _merchant(data.double_charge),
        _money("amount", data.double_charge.spent_cents, "amount charged each time"),
        _date("day", data.double_charge.posted_on, "day of the second charge"),
    )


def _big_purchase(data: TipInput) -> Tip | None:
    if data.big_purchase is None:
        return None
    return _tip(
        TipKind.BIG_PURCHASE,
        "Whoa, {amount} went to {merchant} on {day}! That is a big one, from a place you had not"
        " used before.",
        "If that was you, enjoy it! If it rings no bells, call your bank today.",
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
        "{account} went quiet from {start} to {end}. Suspiciously quiet.",
        "Check for a statement you missed. Without it, your totals look better than they are.",
        Fact("account", FactKind.TEXT, account, "name of the account"),
        _date("start", gap.first_day, "first day without transactions"),
        _date("end", gap.last_day, "last day without transactions"),
    )


def _sort(data: TipInput) -> Tip | None:
    if data.unsorted_shops == 0:
        return None
    return _tip(
        TipKind.SORT,
        "Still looking for a home: {count}.",
        "Tell us once where each one belongs and we will remember it forever.",
        Fact("count", FactKind.SHOPS, data.unsorted_shops, "shops without a category"),
    )


def _old_balance(data: TipInput) -> Tip | None:
    if data.oldest_balance is None:
        return None
    account, day = data.oldest_balance
    if (data.as_of - day).days < STALE_BALANCE_DAYS:
        return None
    return _tip(
        TipKind.OLD_BALANCE,
        "The balance for {account} is from {day}. It is getting a little dusty!",
        "Pop in today's number and your totals will be right again.",
        Fact("account", FactKind.TEXT, account, "name of the account"),
        _date("day", day, "day the balance was last updated"),
    )


def _left_over(data: TipInput) -> int | None:
    # With no pay at all, saying that more goes out than comes in would only rub it in.
    if not data.income_cents:
        return None
    return data.income_cents - sum(data.typical.values())


def _overspending(data: TipInput) -> Tip | None:
    left = _left_over(data)
    if left is None or left >= 0:
        return None
    return _tip(
        TipKind.OVERSPENDING,
        "Heads up: about {short} more goes out than comes in during a usual month.",
        "You can turn this around, and we will help. Start by lowering one or two targets in your"
        " budget.",
        _money("short", -left, "monthly spending above pay"),
    )


def _waste(data: TipInput) -> Tip | None:
    wasted = data.wasted_monthly_cents
    if wasted < NOTICEABLE_WASTE_CENTS:
        return None
    return _tip(
        TipKind.WASTE,
        "About {wasted} a month is slipping away on things like fees and delivery apps. That is"
        " {yearly} a year!",
        "Pick just one to drop this week. Small leak fixed, happy wallet!",
        _money("wasted", wasted, "monthly spending that gives little back"),
        _money("yearly", wasted * 12, "yearly spending that gives little back"),
    )


def _fees(data: TipInput) -> Tip | None:
    fees = data.typical.get(Category.FEES, 0)
    if fees < NOTICEABLE_FEES_CENTS:
        return None
    return _tip(
        TipKind.FEES,
        "Your bank is snacking on your money: about {fees} a month, or {yearly} a year!",
        "Ask for a no-fee account, and pay cards in full when you can. Kitchen closed!",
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
        "Sneaky! {merchant} went up by {increase} and now costs {latest}.",
        "Still love it? Keep it. If not, cancel it, or ask for the old price. It works more often"
        " than you would think!",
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
                "{goal} needs a little love: {required} a month gets you there on time, and you"
                " have planned {planned}.",
                "Bump it up a bit, or move the date. Both are fine, and giving up is not!",
                Fact("goal", FactKind.TEXT, goal.name, "name of the goal"),
                _money("required", required, "monthly amount that meets the deadline"),
                _money("planned", goal.monthly_cents, "monthly amount planned now"),
            )
    return None


def _biggest_rise(data: TipInput) -> CategoryChange | None:
    if not data.comparison.has_previous:
        return None

    def is_noticeable(change: CategoryChange) -> bool:
        return (
            change.category != Category.UNCATEGORIZED
            and change.category not in data.well_spent
            and change.change_cents >= NOTICEABLE_RISE_CENTS
            and change.change_cents * 4 >= change.previous_cents
        )

    risen = [change for change in data.comparison.categories if is_noticeable(change)]
    return max(risen, key=lambda c: c.change_cents, default=None)


def _category_rise(data: TipInput) -> Tip | None:
    change = _biggest_rise(data)
    if change is None:
        return None
    month, partial = data.comparison.month, data.comparison.is_partial
    return _tip(
        TipKind.CATEGORY_RISE,
        f"{more_than_before(change.category, month, is_partial=partial)} That is {{rise}} extra.",
        suggestion(change.category, month, is_partial=partial),
        Fact("category", FactKind.CATEGORY, change.category, "spending category"),
        _money("rise", change.change_cents, "increase in the category"),
    )


def _category_record(data: TipInput) -> Tip | None:
    """The most spent on something in any month of the year. Never what the rise is about."""
    month = data.comparison.month
    year = [index for index, known in enumerate(data.grid.months) if known.year == month.year]
    if month not in data.grid.months or len(year) <= MONTHS_FOR_A_RECORD:
        return None
    here = data.grid.months.index(month)
    rise = _biggest_rise(data)
    records = []
    for category, cents in data.grid.rows:
        others = [cents[index] for index in year if index != here]
        above = cents[here] - max(others)
        usual = sum(others) // len(others)
        if (
            category != Category.UNCATEGORIZED
            and category not in data.well_spent
            and not (rise and rise.category == category)
            and above > 0
            and cents[here] - usual >= NOTICEABLE_RISE_CENTS
        ):
            records.append((cents[here] - usual, category, cents[here]))
    if not records:
        return None
    _, category, spent = max(records)
    when = "This month" if data.comparison.is_partial else month_name[month.month]
    # Only a year that starts in January is all of it.
    whole_year = data.grid.months[year[0]].month == 1
    span = "all year!" if whole_year else "in the {months} we can see!"
    facts = [
        Fact("category", FactKind.CATEGORY, category, "spending category"),
        _money("spent", spent, "spent on the category in the month"),
    ]
    if not whole_year:
        facts.append(Fact("months", FactKind.MONTHS, len(year), "months of this year we know"))
    return _tip(
        TipKind.CATEGORY_RECORD,
        f"New record! {when} you spent the most on {{category}} {span} It came to {{spent}}.",
        suggestion(category, month, is_partial=data.comparison.is_partial),
        *facts,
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
        "Your subscriptions add up to {monthly} a month. That is {yearly} a year!",
        "Drop the one you forgot you had. Yes, that one.",
        _money("monthly", monthly, "monthly subscriptions"),
        _money("yearly", monthly * 12, "yearly subscriptions"),
    )


def _start_a_goal(data: TipInput) -> Tip | None:
    left = _left_over(data)
    if data.goals or left is None or left <= 0:
        return None
    return _tip(
        TipKind.START_A_GOAL,
        "Nice work! You usually have about {left} left over each month.",
        "Give it a job before it wanders off. Start a savings goal!",
        _money("left", left, "money left over each month"),
    )
