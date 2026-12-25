import contextlib
from datetime import date, timedelta

from hypothesis import given
from hypothesis import strategies as st

from affordly.domain.export import safe_cell
from affordly.domain.money import MAX_CENTS, ceil_div, decimal_text, format_cents, parse_amount
from affordly.domain.periods import (
    Month,
    PayFrequency,
    add_months,
    monthly_pay,
    next_pay_on_or_after,
    whole_months_between,
)
from affordly.domain.statements import StatementRow, clean_description, fingerprints

cents = st.integers(-MAX_CENTS, MAX_CENTS)
days = st.dates(date(1995, 1, 1), date(2100, 1, 1))


@given(cents)
def test_amounts_survive_a_round_trip(amount: int) -> None:
    assert parse_amount(decimal_text(amount)) == amount
    assert parse_amount(format_cents(amount)) == amount


@given(st.text(max_size=30))
def test_parsing_either_gives_cents_or_refuses(text: str) -> None:
    with contextlib.suppress(ValueError):
        assert isinstance(parse_amount(text), int)


@given(st.integers(0, MAX_CENTS), st.integers(1, 10_000))
def test_ceil_div_is_the_smallest_share_that_covers_the_total(total: int, parts: int) -> None:
    share = ceil_div(total, parts)
    assert share * parts >= total
    assert (share - 1) * parts < total


@given(days, st.integers(0, 600))
def test_adding_months_lands_in_the_right_month(start: date, months: int) -> None:
    moved = add_months(start, months)
    assert Month.of(moved) == Month.of(start).shift(months)
    assert moved.day <= start.day


@given(days, days)
def test_whole_months_never_overshoots(start: date, end: date) -> None:
    months = whole_months_between(start, end)
    if end >= start:
        assert add_months(start, months) <= end < add_months(start, months + 1)
    else:
        assert months == 0


@given(days, st.sampled_from(PayFrequency), days)
def test_next_payday_is_soon_and_never_in_the_past(
    known: date, frequency: PayFrequency, today: date
) -> None:
    payday = next_pay_on_or_after(known, frequency, today)
    assert today <= payday <= today + timedelta(days=31)


@given(st.integers(0, 10_000_000), st.sampled_from(PayFrequency))
def test_monthly_pay_adds_up_over_a_year(pay: int, frequency: PayFrequency) -> None:
    per_year = {"weekly": 52, "biweekly": 26, "semimonthly": 24, "monthly": 12}[frequency]
    assert abs(monthly_pay(pay, frequency) * 12 - pay * per_year) <= 6


rows = st.builds(
    StatementRow,
    st.dates(date(2026, 1, 1), date(2026, 1, 4)),
    st.sampled_from(["COFFEE", "BOOKS"]),
    st.sampled_from([-500, -700]),
)


@given(st.lists(rows, max_size=30), st.randoms())
def test_row_order_does_not_change_which_rows_are_duplicates(
    statement: list[StatementRow], rng: object
) -> None:
    shuffled = list(statement)
    rng.shuffle(shuffled)  # type: ignore[attr-defined]
    original = fingerprints("account", statement)
    assert len(set(original)) == len(statement)
    assert set(original) == set(fingerprints("account", shuffled))


@given(st.text())
def test_cleaned_text_is_short_single_line_and_never_shows_long_numbers(text: str) -> None:
    cleaned = clean_description(text)
    assert len(cleaned) <= 200
    assert "\n" not in cleaned
    assert clean_description(f"PAY {4111111111111111} {text}").startswith("PAY [number]")


@given(st.text())
def test_exported_cells_cannot_start_a_formula(text: str) -> None:
    assert safe_cell(text)[:1] not in {"=", "+", "-", "@", "\t", "\r"}
