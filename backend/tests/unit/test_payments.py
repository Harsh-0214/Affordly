from datetime import date, timedelta

import pytest
from hypothesis import given
from hypothesis import strategies as st

from affordly.domain.categories import Category
from affordly.domain.payments import Payment, PaymentFrequency, next_due, plan_payments
from affordly.domain.recurring import RecurringCharge, Rhythm

TODAY = date(2026, 10, 10)


def payment(
    amount: int = 50_000,
    frequency: PaymentFrequency = PaymentFrequency.YEARLY,
    first: date = date(2027, 1, 15),
) -> Payment:
    return Payment("p", "Life insurance", amount, frequency, first)


def charge(rhythm: Rhythm, cents: int, due: date, *, active: bool = True) -> RecurringCharge:
    return RecurringCharge(
        "acme", Category.INSURANCE, rhythm, cents, cents, 4, TODAY, due, active, None
    )


@pytest.mark.parametrize(
    ("frequency", "first", "expected"),
    [
        (PaymentFrequency.YEARLY, date(2027, 1, 15), date(2027, 1, 15)),
        (PaymentFrequency.YEARLY, date(2020, 1, 15), date(2027, 1, 15)),
        (PaymentFrequency.YEARLY, date(2020, 10, 10), date(2026, 10, 10)),
        (PaymentFrequency.QUARTERLY, date(2026, 1, 31), date(2026, 10, 31)),
        (PaymentFrequency.QUARTERLY, date(2026, 8, 9), date(2026, 11, 9)),
        (PaymentFrequency.MONTHLY, date(2026, 9, 9), date(2026, 11, 9)),
        (PaymentFrequency.WEEKLY, date(2026, 10, 1), date(2026, 10, 15)),
        (PaymentFrequency.BIWEEKLY, date(2026, 10, 1), date(2026, 10, 15)),
        (PaymentFrequency.ONCE, date(2026, 10, 10), date(2026, 10, 10)),
        (PaymentFrequency.ONCE, date(2026, 10, 9), None),
    ],
)
def test_next_due(frequency: PaymentFrequency, first: date, expected: date | None) -> None:
    assert next_due(payment(frequency=frequency, first=first), TODAY) == expected


def test_the_31st_comes_back_after_a_short_month() -> None:
    monthly = payment(frequency=PaymentFrequency.MONTHLY, first=date(2026, 1, 31))
    assert next_due(monthly, date(2026, 2, 1)) == date(2026, 2, 28)
    assert next_due(monthly, date(2026, 3, 1)) == date(2026, 3, 31)


def test_a_yearly_bill_is_saved_for_a_month_at_a_time() -> None:
    [planned] = plan_payments([payment()], [], TODAY).payments
    assert planned.monthly_cents == 4_167
    # Three whole months are left, so nine months' worth should already be put by.
    assert planned.set_aside_cents == 50_000 - 3 * 4_167


def test_a_bill_due_within_the_month_is_held_back_in_full() -> None:
    plan = plan_payments([payment(first=date(2026, 10, 20))], [], TODAY)
    assert plan.set_aside_cents == 50_000
    assert plan.due_by(date(2026, 10, 24)) == 0


def test_a_payment_more_than_a_year_away_can_wait() -> None:
    far = payment(frequency=PaymentFrequency.ONCE, first=date(2027, 10, 11))
    plan = plan_payments([far], [], TODAY)
    assert (plan.monthly_cents, plan.set_aside_cents) == (0, 0)


def test_a_single_payment_in_the_past_no_longer_counts() -> None:
    past = payment(frequency=PaymentFrequency.ONCE, first=date(2026, 10, 9))
    plan = plan_payments([past], [], TODAY)
    assert (plan.monthly_cents, plan.set_aside_cents) == (0, 0)
    assert plan.payments[0].next_date is None


def test_frequent_payments_count_each_time_they_fall_before_payday() -> None:
    weekly = payment(2_000, PaymentFrequency.WEEKLY, date(2026, 10, 10))
    plan = plan_payments([weekly], [], TODAY)
    assert plan.due_by(date(2026, 10, 24)) == 6_000
    assert plan.due_by(date(2026, 10, 23)) == 4_000
    assert (plan.monthly_cents, plan.set_aside_cents) == (8_667, 0)


def test_a_monthly_bill_already_in_the_statements_is_counted_once() -> None:
    monthly = payment(10_000, PaymentFrequency.MONTHLY, date(2026, 10, 14))
    seen = charge(Rhythm.MONTHLY, 10_500, date(2026, 10, 12))
    plan = plan_payments([monthly], [seen], TODAY)
    assert plan.payments[0].in_statements
    assert (plan.monthly_cents, plan.due_by(date(2026, 10, 24)), plan.replaced) == (0, 0, [])


@pytest.mark.parametrize(
    "other",
    [
        charge(Rhythm.MONTHLY, 12_000, date(2026, 10, 14)),
        charge(Rhythm.MONTHLY, 10_000, date(2026, 10, 25)),
        charge(Rhythm.BIWEEKLY, 10_000, date(2026, 10, 14)),
        charge(Rhythm.MONTHLY, 10_000, date(2026, 10, 14), active=False),
    ],
)
def test_a_different_charge_is_not_mistaken_for_the_same_bill(other: RecurringCharge) -> None:
    monthly = payment(10_000, PaymentFrequency.MONTHLY, date(2026, 10, 14))
    plan = plan_payments([monthly], [other], TODAY)
    assert not plan.payments[0].in_statements
    assert plan.monthly_cents == 10_000


def test_one_charge_matches_only_one_payment() -> None:
    twin = payment(10_000, PaymentFrequency.MONTHLY, date(2026, 10, 14))
    seen = charge(Rhythm.MONTHLY, 10_000, date(2026, 10, 14))
    plan = plan_payments([twin, twin], [seen], TODAY)
    assert sorted(p.in_statements for p in plan.payments) == [False, True]


def test_a_yearly_bill_in_the_statements_is_still_saved_for_and_replaces_the_charge() -> None:
    seen = charge(Rhythm.YEARLY, 50_000, date(2027, 1, 14))
    plan = plan_payments([payment()], [seen], TODAY)
    assert plan.replaced == [seen]
    assert plan.monthly_cents == 4_167


days = st.dates(date(2020, 1, 1), date(2035, 12, 31))


@given(st.sampled_from(PaymentFrequency), days, days)
def test_next_due_is_never_in_the_past_and_nothing_is_skipped(
    frequency: PaymentFrequency, first: date, today: date
) -> None:
    due = next_due(payment(frequency=frequency, first=first), today)
    if due is None:
        assert frequency is PaymentFrequency.ONCE
        return
    assert due >= max(first, today)
    if due > max(first, today):
        between = max(first, today) + timedelta(days=(due - max(first, today)).days // 2)
        assert next_due(payment(frequency=frequency, first=first), between) == due


@given(st.integers(1, 10_000_000), st.sampled_from(PaymentFrequency), days, days)
def test_saving_as_planned_covers_the_bill_when_it_comes(
    amount: int, frequency: PaymentFrequency, first: date, today: date
) -> None:
    [planned] = plan_payments([payment(amount, frequency, first)], [], today).payments
    assert 0 <= planned.set_aside_cents <= amount
    assert planned.monthly_cents >= 0
    if planned.monthly_cents and planned.next_date and frequency in {"once", "quarterly", "yearly"}:
        months = (planned.next_date - today).days / 28
        assert planned.set_aside_cents + planned.monthly_cents * (months + 1) >= amount
