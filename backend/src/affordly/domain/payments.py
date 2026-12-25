"""Payments a person tells us about, such as life insurance every January.

Frequent payments are held back when they are due before payday. Payments that come up less than
once a month are saved for a little at a time, so a big one never arrives as a surprise.
"""

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal
from enum import StrEnum

from affordly.domain.money import ceil_cents, ceil_div
from affordly.domain.periods import add_months, whole_months_between
from affordly.domain.recurring import RecurringCharge


class PaymentFrequency(StrEnum):
    ONCE = "once"
    WEEKLY = "weekly"
    BIWEEKLY = "biweekly"
    MONTHLY = "monthly"
    QUARTERLY = "quarterly"
    YEARLY = "yearly"


_STEP_DAYS = {PaymentFrequency.WEEKLY: 7, PaymentFrequency.BIWEEKLY: 14}
_STEP_MONTHS = {
    PaymentFrequency.MONTHLY: 1,
    PaymentFrequency.QUARTERLY: 3,
    PaymentFrequency.YEARLY: 12,
}
_PER_YEAR = {PaymentFrequency.WEEKLY: 52, PaymentFrequency.BIWEEKLY: 26}
_MONTHS_TO_SAVE = {
    PaymentFrequency.ONCE: 12,
    PaymentFrequency.QUARTERLY: 3,
    PaymentFrequency.YEARLY: 12,
}
_PLAN_AHEAD_MONTHS = 12
_SAME_AMOUNT_PERCENT = 10
_SAME_DATE_DAYS = 5


@dataclass(frozen=True)
class Payment:
    id: str
    name: str
    amount_cents: int
    frequency: PaymentFrequency
    first_date: date


@dataclass(frozen=True)
class PlannedPayment:
    payment: Payment
    next_date: date | None
    monthly_cents: int
    set_aside_cents: int
    in_statements: bool

    @property
    def listed_as_charge(self) -> bool:
        """The charge found in the statements stands for it, so it is not counted again."""
        return self.in_statements and self.payment.frequency not in _MONTHS_TO_SAVE


@dataclass(frozen=True)
class PaymentPlan:
    payments: list[PlannedPayment]
    replaced: list[RecurringCharge]
    """Charges from statements that a payment here already covers in full."""

    @property
    def monthly_cents(self) -> int:
        return sum(planned.monthly_cents for planned in self.payments)

    @property
    def set_aside_cents(self) -> int:
        return sum(planned.set_aside_cents for planned in self.payments)

    def due_by(self, end: date) -> int:
        """Frequent payments from now to the end date. The rest are in what is set aside."""
        total = 0
        for planned in self.payments:
            payment, due = planned.payment, planned.next_date
            if planned.in_statements or payment.frequency in _MONTHS_TO_SAVE:
                continue
            while due is not None and due <= end:
                total += payment.amount_cents
                due = next_due(payment, due + timedelta(days=1))
        return total


def next_due(payment: Payment, today: date) -> date | None:
    """The first date that is today or later. None once a single payment has passed."""
    first = payment.first_date
    if first >= today:
        return first
    if payment.frequency is PaymentFrequency.ONCE:
        return None
    if days := _STEP_DAYS.get(payment.frequency):
        return today + timedelta(days=(first - today).days % days)
    step = _STEP_MONTHS[payment.frequency]
    months = (today.year - first.year) * 12 + today.month - first.month
    # Count from the first date each time, so the 31st does not drift to the 28th.
    due = add_months(first, months // step * step)
    return due if due >= today else add_months(first, (months // step + 1) * step)


def plan_payments(
    payments: Iterable[Payment], recurring: Sequence[RecurringCharge], today: date
) -> PaymentPlan:
    unmatched = [charge for charge in recurring if charge.is_active]
    planned, replaced = [], []
    for payment in payments:
        match = next((charge for charge in unmatched if _is_same(payment, charge)), None)
        if match:
            unmatched.remove(match)
            if payment.frequency in _MONTHS_TO_SAVE:
                replaced.append(match)
        planned.append(_plan(payment, today, in_statements=match is not None))
    planned.sort(key=lambda p: (p.next_date or date.max, p.payment.name))
    return PaymentPlan(planned, replaced)


def _is_same(payment: Payment, charge: RecurringCharge) -> bool:
    if payment.frequency.value != charge.rhythm.value:
        return False
    difference = abs(payment.amount_cents - charge.latest_cents)
    if difference * 100 > charge.latest_cents * _SAME_AMOUNT_PERCENT:
        return False
    slack = timedelta(days=_SAME_DATE_DAYS)
    due = next_due(payment, charge.next_expected - slack)
    return due is not None and due <= charge.next_expected + slack


def _plan(payment: Payment, today: date, *, in_statements: bool) -> PlannedPayment:
    due = next_due(payment, today)
    if due is None or add_months(today, _PLAN_AHEAD_MONTHS) < due:
        return PlannedPayment(payment, due, 0, 0, in_statements)
    monthly, set_aside = _monthly_share(payment), 0
    if payment.frequency in _MONTHS_TO_SAVE:
        still_to_come = monthly * whole_months_between(today, due)
        set_aside = max(payment.amount_cents - still_to_come, 0)
    # Usual spending covers three months, so it already holds everything but a yearly bill.
    if in_statements and payment.frequency is not PaymentFrequency.YEARLY:
        monthly = 0
    return PlannedPayment(payment, due, monthly, set_aside, in_statements)


def _monthly_share(payment: Payment) -> int:
    if months := _MONTHS_TO_SAVE.get(payment.frequency):
        return ceil_div(payment.amount_cents, months)
    return ceil_cents(Decimal(payment.amount_cents) * _PER_YEAR.get(payment.frequency, 12) / 12)
