from dataclasses import replace
from datetime import date, timedelta

import pytest
from hypothesis import given
from hypothesis import strategies as st

from affordly.domain.affordability import MoneyNow, Reason, Verdict, can_afford, find_price
from affordly.domain.goals import Goal

TODAY = date(2026, 3, 1)


def money(
    cash: int = 300_000,
    cushion: int = 100_000,
    income: int = 400_000,
    spending: int = 300_000,
    recurring: int = 0,
    bills: int = 0,
    payday_in: int = 0,
) -> MoneyNow:
    payday = TODAY + timedelta(days=payday_in)
    return MoneyNow(cash, cushion, income, spending, recurring, bills, payday)


def saving(monthly: int, target: int = 600_000) -> Goal:
    return Goal("trip", "Trip", target, 0, monthly, None)


def test_yes_when_spare_cash_covers_the_exact_price() -> None:
    answer = can_afford(200_000, money(), [], TODAY)
    assert (answer.verdict, answer.reason) == (Verdict.YES, Reason.COVERED)
    assert (answer.spare_now_cents, answer.gap_cents, answer.months) == (200_000, 0, 0)
    assert answer.afford_date == TODAY


def test_one_cent_more_is_not_yet() -> None:
    answer = can_afford(200_001, money(), [], TODAY)
    assert answer.verdict is Verdict.NOT_YET
    assert (answer.gap_cents, answer.months) == (1, 1)
    assert answer.afford_date == date(2026, 4, 1)


def test_bills_and_everyday_spending_until_payday_are_held_back() -> None:
    answer = can_afford(100_000, money(recurring=160_000, bills=150_000, payday_in=14), [], TODAY)
    # $1,400 of everyday spending a month, 14 of 30.42 days, rounded up, plus the bills.
    assert answer.until_payday_cents == 150_000 + 64_439
    assert answer.spare_now_cents == 300_000 - 100_000 - 214_439
    assert answer.gap_cents == 114_439


def test_goal_savings_come_first_and_pausing_them_shows_the_cost() -> None:
    answer = can_afford(400_000, money(), [saving(60_000)], TODAY)
    assert (answer.monthly_free_cents, answer.months) == (40_000, 5)
    assert answer.sooner is not None
    assert (answer.sooner.months, answer.sooner.buy_date) == (2, date(2026, 5, 1))
    [effect] = answer.sooner.effects
    assert (effect.planned_date, effect.delayed_date) == (date(2027, 1, 1), date(2027, 3, 1))


def test_finished_goals_do_not_use_up_money() -> None:
    done = Goal("done", "Laptop", 1_000, 1_000, 90_000, None)
    answer = can_afford(300_000, money(), [done], TODAY)
    assert answer.monthly_free_cents == 100_000
    assert answer.sooner is None


def test_card_debt_and_bigger_bills_come_off_what_is_free_now() -> None:
    now = replace(money(), card_debt_cents=30_000, set_aside_cents=45_000)
    assert can_afford(125_000, now, [], TODAY).verdict is Verdict.YES
    answer = can_afford(125_001, now, [], TODAY)
    assert (answer.spare_now_cents, answer.verdict) == (125_000, Verdict.NOT_YET)


def test_scheduled_payments_slow_down_saving() -> None:
    now = replace(money(), scheduled_monthly_cents=50_000)
    answer = can_afford(300_000, now, [], TODAY)
    assert (answer.monthly_free_cents, answer.months) == (50_000, 2)


def test_no_when_nothing_is_left_over() -> None:
    answer = can_afford(250_000, money(income=290_000), [], TODAY)
    assert (answer.verdict, answer.reason) == (Verdict.NO, Reason.NOTHING_LEFT_OVER)
    assert answer.afford_date is None


def test_no_but_pausing_goals_could_still_work() -> None:
    answer = can_afford(250_000, money(), [saving(100_000)], TODAY)
    assert answer.reason is Reason.NOTHING_LEFT_OVER
    assert answer.sooner is not None
    assert answer.sooner.months == 1


@pytest.mark.parametrize(
    ("gap", "verdict"), [(2_400_000, Verdict.NOT_YET), (2_400_001, Verdict.NO)]
)
def test_two_years_is_the_longest_wait_we_call_not_yet(gap: int, verdict: Verdict) -> None:
    assert can_afford(200_000 + gap, money(), [], TODAY).verdict is verdict


@pytest.mark.parametrize(
    ("text", "price"),
    [
        ("a $900 bike", 90_000),
        ("couch for $1,249.99", 124_999),
        ("shoes, 80 dollars", 8_000),
        ("a 120 CAD jacket", 12_000),
        ("iPhone 15", None),
        ("2 tickets", None),
        ("a bike for $900 or $1,000", None),
        ("a $0 thing", None),
        ("$1,2,3", None),
        ("a boat for $48k", 4_800_000),
        ("a $1.5K bike", 150_000),
        ("a house for $1.2 million", 120_000_000),
        ("5 grand", 500_000),
        ("$48 kettle", 4_800),
        ("$999999999999999k", None),
        ("", None),
    ],
)
def test_price_is_read_only_when_it_is_clear(text: str, price: int | None) -> None:
    assert find_price(text) == price


amount = st.integers(0, 10_000_000)


@given(st.integers(1, 10_000_000), st.integers(1, 10_000_000), amount, amount, amount, amount)
def test_a_higher_price_never_gets_a_better_answer(
    price: int, extra: int, cash: int, cushion: int, income: int, spending: int
) -> None:
    now = money(cash, cushion, income, spending, payday_in=9)
    rank = [Verdict.YES, Verdict.NOT_YET, Verdict.NO]
    cheap = can_afford(price, now, [saving(5_000)], TODAY)
    dear = can_afford(price + extra, now, [saving(5_000)], TODAY)
    assert rank.index(cheap.verdict) <= rank.index(dear.verdict)


@given(st.integers(1, 10_000_000), amount, amount, amount, amount)
def test_waiting_the_promised_months_is_enough_and_not_too_long(
    price: int, cash: int, cushion: int, income: int, spending: int
) -> None:
    answer = can_afford(price, money(cash, cushion, income, spending), [], TODAY)
    if answer.verdict is Verdict.NOT_YET:
        assert answer.months is not None
        after = answer.spare_now_cents + answer.months * answer.monthly_free_cents
        assert after >= price
        assert after - answer.monthly_free_cents < price
