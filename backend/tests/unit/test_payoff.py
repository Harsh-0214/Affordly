from hypothesis import given
from hypothesis import strategies as st

from affordly.domain.payoff import Payoff, first_interest, pay_off, usual_payment


def test_a_payment_that_covers_everything_takes_one_month() -> None:
    assert pay_off(10_000, 0, 10_000) == Payoff(1, 0)
    # 12% a year is 1% a month.
    assert pay_off(10_000, 1_200, 10_100) == Payoff(1, 100)
    assert pay_off(10_000, 1_200, 10_099) == Payoff(2, 100)


def test_a_payment_below_the_interest_never_clears_it() -> None:
    assert first_interest(100_000, 2_400) == 2_000
    assert pay_off(100_000, 2_400, 2_000) is None
    # It would clear, but only after more than fifty years.
    assert pay_off(10_000_000, 2_400, 200_001) is None


def test_without_interest_it_is_plain_division() -> None:
    assert pay_off(120_000, 0, 10_000) == Payoff(12, 0)


@given(st.integers(1, 5_000_000), st.integers(0, 3_000), st.integers(1_000, 500_000))
def test_paying_more_is_never_slower_and_never_costs_more(
    owed: int, rate: int, monthly: int
) -> None:
    plan, faster = pay_off(owed, rate, monthly), pay_off(owed, rate, monthly + 5_000)
    if plan:
        assert faster is not None
        assert faster.months <= plan.months
        assert faster.interest_cents <= plan.interest_cents
        # Nothing is lost on the way: the payments add up to the debt and its interest.
        total = owed + plan.interest_cents
        assert monthly * (plan.months - 1) < total <= monthly * plan.months


def test_the_usual_payment_comes_from_recent_months() -> None:
    assert usual_payment(500_000, [0, 30_000, 20_000, 10_000, 90_000]) == 20_000
    assert usual_payment(500_000, [0, 0]) == 15_000
    assert usual_payment(5_000, []) == 1_000
