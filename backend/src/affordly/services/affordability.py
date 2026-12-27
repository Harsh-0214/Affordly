from dataclasses import dataclass
from datetime import timedelta
from enum import StrEnum

from affordly.domain.affordability import Answer, MoneyNow, can_afford
from affordly.domain.periods import PayFrequency, next_pay_on_or_after
from affordly.domain.recurring import due_between
from affordly.services.profile import has_no_pay_for_now
from affordly.services.snapshot import Snapshot

DAYS_WITHOUT_A_PAYDAY = 30


class Missing(StrEnum):
    SPENDING = "spending"
    PAY = "pay"
    PAYDAY = "payday"
    CASH = "cash"


@dataclass(frozen=True)
class Assessment:
    answer: Answer
    money: MoneyNow


def missing_details(snapshot: Snapshot) -> list[Missing]:
    profile = snapshot.profile
    checks = {
        Missing.SPENDING: snapshot.data_through is None,
        Missing.PAY: snapshot.income_cents is None,
        Missing.PAYDAY: profile.next_pay_date is None and not has_no_pay_for_now(profile),
        Missing.CASH: snapshot.spending_money is None,
    }
    return [detail for detail, is_missing in checks.items() if is_missing]


def assess(snapshot: Snapshot, price_cents: int) -> Assessment | None:
    """None if a needed detail is missing. We ask for it rather than guess."""
    profile = snapshot.profile
    cash = snapshot.spending_money
    plan = snapshot.payment_plan
    if snapshot.data_through is None or snapshot.income_cents is None or cash is None:
        return None
    # Pay due today may already be in the balance they typed, so look past it.
    tomorrow = snapshot.today + timedelta(days=1)
    has_payday = not has_no_pay_for_now(profile)
    if not has_payday:
        through = snapshot.today + timedelta(days=DAYS_WITHOUT_A_PAYDAY)
    elif profile.pay_frequency is None or profile.next_pay_date is None:
        return None
    else:
        through = next_pay_on_or_after(
            profile.next_pay_date, PayFrequency(profile.pay_frequency), tomorrow
        )
    money = MoneyNow(
        cash_cents=cash.cash_cents,
        cushion_cents=snapshot.cushion_cents,
        income_cents=snapshot.income_cents,
        typical_spending_cents=snapshot.typical.total_cents,
        recurring_monthly_cents=sum(c.monthly_cents for c in snapshot.recurring if c.is_active),
        bills_due_cents=due_between(
            [charge for charge in snapshot.recurring if charge not in plan.replaced],
            tomorrow,
            through,
            data_through=snapshot.data_through,
        )
        + plan.due_by(through),
        through=through,
        card_debt_cents=cash.card_debt_cents,
        set_aside_cents=plan.set_aside_cents,
        scheduled_monthly_cents=plan.monthly_cents,
        has_payday=has_payday,
    )
    return Assessment(can_afford(price_cents, money, snapshot.all_goals, snapshot.today), money)
