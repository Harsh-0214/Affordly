"""Bills on the way: charges that repeat, and payments the person told us about."""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, timedelta

from affordly.domain.payments import PaymentPlan, next_due
from affordly.domain.recurring import RecurringCharge, next_charge_date


@dataclass(frozen=True)
class Bill:
    name: str
    due: date
    amount_cents: int
    is_estimate: bool
    """True when we worked it out from past charges, so the day and the amount may differ."""


def upcoming_bills(
    plan: PaymentPlan, recurring: Iterable[RecurringCharge], today: date, end: date
) -> list[Bill]:
    """Every bill from today to the end date, soonest first. Nothing is listed twice."""
    bills: list[Bill] = []
    for charge in recurring:
        if not charge.is_active or charge in plan.replaced:
            continue
        due = charge.next_expected
        while due <= end:
            if due >= today:
                bills.append(Bill(charge.merchant, due, charge.latest_cents, is_estimate=True))
            due = next_charge_date(due, charge.rhythm)
    for planned in plan.payments:
        if planned.listed_as_charge:
            continue
        payment = planned.payment
        next_date = next_due(payment, today)
        while next_date is not None and next_date <= end:
            bills.append(Bill(payment.name, next_date, payment.amount_cents, is_estimate=False))
            next_date = next_due(payment, next_date + timedelta(days=1))
    return sorted(bills, key=lambda bill: (bill.due, -bill.amount_cents, bill.name))
