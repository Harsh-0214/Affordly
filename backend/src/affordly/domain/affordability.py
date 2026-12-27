"""Can I afford this? One purchase, paid once, from money the person already has or will save."""

import re
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from enum import StrEnum

from affordly.domain.goals import Goal, finish_date, months_to_cover
from affordly.domain.money import MAX_CENTS, ceil_cents, parse_amount
from affordly.domain.periods import DAYS_PER_MONTH, add_months

LONGEST_WAIT_MONTHS = 24

_AMOUNT = r"(\d[\d,]*(?:\.\d{1,2})?)"
_PRICE = re.compile(
    rf"C?\$\s?{_AMOUNT}(?:\s?(k|m|thousand|grand|million)\b)?"
    rf"|\b{_AMOUNT}\s?(?:(thousand|grand|million)\b|(?:dollars|bucks|CAD)\b)",
    re.IGNORECASE,
)
_SCALE = {"k": 1_000, "thousand": 1_000, "grand": 1_000, "m": 1_000_000, "million": 1_000_000}


class Verdict(StrEnum):
    YES = "yes"
    NOT_YET = "not_yet"
    NO = "no"


class Reason(StrEnum):
    COVERED = "covered"
    SAVE_FIRST = "save_first"
    TAKES_TOO_LONG = "takes_too_long"
    NOTHING_LEFT_OVER = "nothing_left_over"


@dataclass(frozen=True)
class MoneyNow:
    cash_cents: int
    cushion_cents: int
    income_cents: int
    typical_spending_cents: int
    recurring_monthly_cents: int
    bills_due_cents: int
    through: date
    """The next payday. Without one, a day far enough ahead to be safe."""
    card_debt_cents: int = 0
    set_aside_cents: int = 0
    scheduled_monthly_cents: int = 0
    has_payday: bool = True


@dataclass(frozen=True)
class MonthlySurplus:
    goal_saving_cents: int
    left_over_cents: int


@dataclass(frozen=True)
class GoalEffect:
    goal_id: str
    name: str
    planned_date: date
    delayed_date: date


@dataclass(frozen=True)
class SoonerOption:
    """Pausing goal savings gets the item sooner, at a cost to each goal."""

    months: int
    buy_date: date
    effects: list[GoalEffect]


@dataclass(frozen=True)
class Answer:
    verdict: Verdict
    reason: Reason
    price_cents: int
    needed_cents: int
    """Bills and everyday spending to cover first, until the next payday if there is one."""
    has_payday: bool
    card_debt_cents: int
    set_aside_cents: int
    spare_now_cents: int
    gap_cents: int
    goal_saving_cents: int
    monthly_free_cents: int
    months: int | None
    afford_date: date | None
    sooner: SoonerOption | None


def find_price(text: str) -> int | None:
    """Read a price only if it is clearly marked as one. "iPhone 15" is not a price."""
    found = _PRICE.findall(text)
    prices = {(a or b, (scale_a or scale_b).lower()) for a, scale_a, b, scale_b in found}
    if len(prices) != 1:
        return None
    amount, scale = prices.pop()
    try:
        cents = parse_amount(amount) * _SCALE.get(scale, 1)
    except ValueError:
        return None
    return cents if 0 < cents <= MAX_CENTS else None


def needed_first(money: MoneyNow, today: date) -> int:
    """Known bills due by then, plus a share of everyday spending for the days left."""
    days = max((money.through - today).days, 0)
    everyday = max(money.typical_spending_cents - money.recurring_monthly_cents, 0)
    return money.bills_due_cents + ceil_cents(Decimal(everyday) * days / DAYS_PER_MONTH)


def monthly_surplus(money: MoneyNow, goals: Sequence[Goal]) -> MonthlySurplus:
    """What is left of a usual month's pay after spending, scheduled payments and goals."""
    goal_saving = sum(goal.active_monthly_cents for goal in goals)
    costs = money.typical_spending_cents + money.scheduled_monthly_cents
    return MonthlySurplus(goal_saving, money.income_cents - costs - goal_saving)


def can_afford(price_cents: int, money: MoneyNow, goals: Sequence[Goal], today: date) -> Answer:
    needed = needed_first(money, today)
    spare_now = (
        money.cash_cents
        - money.card_debt_cents
        - money.cushion_cents
        - needed
        - money.set_aside_cents
    )
    surplus = monthly_surplus(money, goals)
    goal_saving, monthly_free = surplus.goal_saving_cents, surplus.left_over_cents
    gap = max(price_cents - spare_now, 0)
    months = months_to_cover(gap, monthly_free)

    if gap == 0:
        verdict, reason = Verdict.YES, Reason.COVERED
    elif monthly_free <= 0:
        verdict, reason = Verdict.NO, Reason.NOTHING_LEFT_OVER
    elif months is None or months > LONGEST_WAIT_MONTHS:
        verdict, reason = Verdict.NO, Reason.TAKES_TOO_LONG
    else:
        verdict, reason = Verdict.NOT_YET, Reason.SAVE_FIRST

    return Answer(
        verdict=verdict,
        reason=reason,
        price_cents=price_cents,
        needed_cents=needed,
        has_payday=money.has_payday,
        card_debt_cents=money.card_debt_cents,
        set_aside_cents=money.set_aside_cents,
        spare_now_cents=spare_now,
        gap_cents=gap,
        goal_saving_cents=goal_saving,
        monthly_free_cents=monthly_free,
        months=months,
        afford_date=None if months is None else add_months(today, months),
        sooner=_pause_goals(gap, months, monthly_free + goal_saving, goals, today),
    )


def _pause_goals(
    gap: int, months: int | None, monthly_without_goals: int, goals: Sequence[Goal], today: date
) -> SoonerOption | None:
    pause = months_to_cover(gap, monthly_without_goals)
    if not pause or pause > LONGEST_WAIT_MONTHS or (months is not None and pause >= months):
        return None
    effects = [
        GoalEffect(goal.id, goal.name, planned, add_months(planned, pause))
        for goal in goals
        if goal.active_monthly_cents and (planned := finish_date(goal, today))
    ]
    return SoonerOption(pause, add_months(today, pause), effects)
