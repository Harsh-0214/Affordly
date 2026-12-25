from dataclasses import replace
from datetime import date
from decimal import Decimal

import pytest
from hypothesis import given
from hypothesis import strategies as st

from affordly.domain.facts import to_segments
from affordly.domain.house import (
    HousePlan,
    LeverKind,
    Province,
    build_mortgage,
    cash_needed,
    income_needed,
    minimum_down_payment,
    monthly_payment,
    plan_house,
    stress_rate,
)
from affordly.domain.house_text import house_facts, house_text
from affordly.domain.mortgage_rules import RULES

TODAY = date(2026, 12, 25)
PLAN = HousePlan(
    price_cents=50_000_000,
    province=Province.AB,
    saved_cents=2_000_000,
    monthly_cents=100_000,
    down_payment_cents=None,
    gross_income_cents=9_000_000,
    debt_cents=40_000,
    rate_bps=450,
    amortization_years=25,
    first_home_or_new=True,
    property_tax_cents=None,
    heating_cents=None,
    condo_fee_cents=0,
)


@pytest.mark.parametrize(
    ("price", "down"),
    [
        (40_000_000, 2_000_000),
        (50_000_000, 2_500_000),
        (50_000_100, 2_500_010),
        (80_000_000, 5_500_000),
        (149_999_900, 12_499_990),
        (150_000_000, 30_000_000),
        (1, 1),
    ],
)
def test_smallest_down_payment(price: int, down: int) -> None:
    assert minimum_down_payment(price) == down


def test_payment_uses_canadian_compounding() -> None:
    # Monthly compounding would give 2,338.36. Twice a year, the Canadian way, gives 2,326.42.
    assert monthly_payment(40_000_000, Decimal("0.05"), 25) == 232_642


def test_payment_without_interest() -> None:
    assert monthly_payment(30_000_000, Decimal(0), 25) == 100_000


@pytest.mark.parametrize(("bps", "rate"), [(200, "0.0525"), (325, "0.0525"), (326, "0.0526")])
def test_stress_rate_has_a_floor(bps: int, rate: str) -> None:
    assert stress_rate(bps) == Decimal(rate)


@pytest.mark.parametrize(
    ("down", "premium_rate"),
    [
        (None, "0.04"),
        (4_999_900, "0.04"),
        (5_000_000, "0.031"),
        (7_500_000, "0.028"),
        (9_999_900, "0.028"),
        (10_000_000, "0"),
    ],
)
def test_insurance_tiers(down: int | None, premium_rate: str) -> None:
    mortgage = build_mortgage(replace(PLAN, down_payment_cents=down))
    base = PLAN.price_cents - mortgage.down_payment_cents
    assert mortgage.premium_cents == round(base * Decimal(premium_rate))
    assert mortgage.is_insured is (premium_rate != "0")
    assert mortgage.loan_cents == base + mortgage.premium_cents


def test_a_down_payment_below_the_minimum_is_raised_to_it() -> None:
    mortgage = build_mortgage(replace(PLAN, down_payment_cents=100))
    assert mortgage.down_payment_cents == mortgage.minimum_down_cents == 2_500_000


def test_long_insured_loans_are_limited_to_first_homes_and_new_builds() -> None:
    thirty = replace(PLAN, amortization_years=30)
    allowed = build_mortgage(thirty)
    assert (allowed.amortization_years, allowed.premium_cents) == (30, 1_995_000)
    refused = build_mortgage(replace(thirty, first_home_or_new=False))
    assert (refused.amortization_years, refused.premium_cents) == (25, 1_900_000)
    uninsured = replace(thirty, first_home_or_new=False, down_payment_cents=10_000_000)
    assert build_mortgage(uninsured).amortization_years == 30


def test_cash_needed_includes_closing_costs_and_tax_on_insurance() -> None:
    assert cash_needed(PLAN) == 2_500_000 + 2_000_000
    ontario = replace(PLAN, province=Province.ON)
    assert cash_needed(ontario) == 2_500_000 + 2_000_000 + 152_000


def test_gap_and_ready_date() -> None:
    result = plan_house(PLAN, TODAY)
    assert result.cash_gap_cents == 2_500_000
    assert result.ready_on == date(2029, 1, 25)
    assert [lever.kind for lever in result.cash_levers] == [LeverKind.KEEP_SAVING]
    never = plan_house(replace(PLAN, monthly_cents=0), TODAY)
    assert never.ready_on is None
    [save_more] = never.cash_levers
    assert (save_more.kind, save_more.amount_cents) == (LeverKind.SAVE_MORE, 69_445)


def test_every_income_lever_closes_the_gap_by_itself() -> None:
    result = plan_house(PLAN, TODAY)
    assert result.income_gap_cents > 0
    amounts = {lever.kind: lever.amount_cents for lever in result.income_levers}
    price = amounts[LeverKind.LOWER_PRICE]
    down = amounts[LeverKind.BIGGER_DOWN_PAYMENT]
    assert price
    assert down
    income = PLAN.gross_income_cents
    assert income_needed(replace(PLAN, price_cents=price)) <= income
    assert income_needed(replace(PLAN, price_cents=price + 100)) > income
    assert income_needed(replace(PLAN, down_payment_cents=down)) <= income
    assert income_needed(replace(PLAN, down_payment_cents=down - 100)) > income


def test_less_debt_and_a_longer_loan_can_be_enough() -> None:
    tight = replace(PLAN, price_cents=30_000_000, gross_income_cents=7_500_000, debt_cents=100_000)
    levers = {x.kind: x for x in plan_house(tight, TODAY).income_levers}
    cut = levers[LeverKind.LESS_DEBT].amount_cents
    assert cut
    assert income_needed(replace(tight, debt_cents=100_000 - cut)) <= 7_500_000
    assert income_needed(replace(tight, debt_cents=100_000 - cut + 1)) > 7_500_000

    close = replace(PLAN, gross_income_cents=income_needed(PLAN) - 100)
    kinds = {x.kind for x in plan_house(close, TODAY).income_levers}
    assert LeverKind.LONGER_LOAN in kinds


def test_explanation_names_only_known_facts() -> None:
    for change in ({}, {"monthly_cents": 0}, {"saved_cents": 60_000_000}, {"debt_cents": 0}):
        plan = replace(PLAN, **change)
        result = plan_house(plan, TODAY)
        segments = to_segments(house_text(result), house_facts(plan, result))
        assert not any("{" in (segment.text or "") for segment in segments)


def test_no_gap_means_no_levers() -> None:
    rich = replace(PLAN, saved_cents=60_000_000, gross_income_cents=50_000_000)
    result = plan_house(rich, TODAY)
    assert (result.cash_gap_cents, result.income_gap_cents) == (0, 0)
    assert result.cash_levers == result.income_levers == []
    assert result.ready_on == TODAY


def test_no_income_supports_no_price() -> None:
    result = plan_house(replace(PLAN, gross_income_cents=0), TODAY)
    assert result.price_by_income_cents == 0
    assert LeverKind.LOWER_PRICE not in {lever.kind for lever in result.income_levers}


def test_savings_above_the_insured_limit_are_searched_too() -> None:
    result = plan_house(replace(PLAN, saved_cents=36_000_000), TODAY)
    assert result.price_by_savings_cents == 150_000_000
    just_short = plan_house(replace(PLAN, saved_cents=35_999_900), TODAY)
    assert just_short.price_by_savings_cents == 149_999_900


def test_rules_file_states_where_each_rule_comes_from() -> None:
    assert RULES.version
    assert len(RULES.info) == 8
    for rule in RULES.info:
        assert rule.status in {"verified", "unverified"}
        assert rule.sources
        for source in rule.sources:
            host = source.removeprefix("https://").partition("/")[0]
            assert host in {"www.canada.ca", "www.cmhc-schl.gc.ca", "www.osfi-bsif.gc.ca"}


@given(
    st.integers(100_000, 200_000_000),
    st.integers(1, 1_500),
    st.sampled_from([5, 10, 25, 30]),
)
def test_payments_clear_the_loan(loan: int, bps: int, years: int) -> None:
    rate = Decimal(bps) / 10_000
    payment = monthly_payment(loan, rate, years)
    balance = Decimal(loan)
    growth = (1 + rate / 2) ** (Decimal(1) / 6)
    for _ in range(years * 12):
        balance = balance * growth - payment
    # Rounding each payment by up to half a cent can only leave this much behind.
    assert abs(balance) <= growth ** (years * 12) * years * 12


@given(st.integers(1_000_000, 300_000_000), st.integers(100, 10_000_000), st.booleans())
def test_a_higher_price_never_needs_less_income_on_the_same_side_of_the_limit(
    price: int, extra: int, first_home: bool
) -> None:
    limit = RULES.insured_price_limit_cents
    if price < limit <= price + extra:
        return
    plan = replace(PLAN, price_cents=price, first_home_or_new=first_home)
    # Rounding the payment and tax to whole cents can move the yearly figure by a few cents.
    assert income_needed(plan) <= income_needed(replace(plan, price_cents=price + extra)) + 40
