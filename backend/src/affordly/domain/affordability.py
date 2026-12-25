"""Can I afford this? One purchase, paid once, from money the person already has or will save."""

import re
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from enum import StrEnum

from affordly.domain.goals import Goal, finish_date, months_to_cover
from affordly.domain.money import ceil_cents, parse_amount
from affordly.domain.periods import DAYS_PER_MONTH, add_months

LONGEST_WAIT_MONTHS = 24

_PRICE = re.compile(
    r"(?:C?\$\s?(\d[\d,]*(?:\.\d{1,2})?))|(?:\b(\d[\d,]*(?:\.\d{1,2})?)\s?(?:dollars|bucks|CAD)\b)",
    re.IGNORECASE,
)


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
    bills_before_payday_cents: int
    next_payday: date
    card_debt_cents: int = 0
    set_aside_cents: int = 0
    scheduled_monthly_cents: int = 0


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
    until_payday_cents: int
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
    prices = {a or b for a, b in _PRICE.findall(text)}
    if len(prices) != 1:
        return None
    try:
        return parse_amount(prices.pop()) or None
    except ValueError:
        return None


def needed_until_payday(money: MoneyNow, today: date) -> int:
    """Known bills due by payday, plus a share of everyday spending for the days left."""
    days = max((money.next_payday - today).days, 0)
    everyday = max(money.typical_spending_cents - money.recurring_monthly_cents, 0)
    return money.bills_before_payday_cents + ceil_cents(Decimal(everyday) * days / DAYS_PER_MONTH)


def can_afford(price_cents: int, money: MoneyNow, goals: Sequence[Goal], today: date) -> Answer:
    until_payday = needed_until_payday(money, today)
    spare_now = (
        money.cash_cents
        - money.card_debt_cents
        - money.cushion_cents
        - until_payday
        - money.set_aside_cents
    )
    goal_saving = sum(goal.active_monthly_cents for goal in goals)
    monthly_costs = money.typical_spending_cents + money.scheduled_monthly_cents
    monthly_free = money.income_cents - monthly_costs - goal_saving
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
        until_payday_cents=until_payday,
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
