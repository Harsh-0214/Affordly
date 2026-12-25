from datetime import date

from hypothesis import given
from hypothesis import strategies as st

from affordly.domain.categories import Category
from affordly.domain.ledger import Entry
from affordly.domain.periods import Month
from affordly.domain.spending import (
    compare_with_previous,
    monthly_totals,
    running_totals,
    typical_month,
)


def entry(
    day: str, cents: int, category: Category = Category.GROCERIES, account: str = "a"
) -> Entry:
    return Entry(account, date.fromisoformat(day), "SHOP", cents, category)


def test_a_part_month_is_compared_with_the_same_days_last_month() -> None:
    entries = [
        entry("2026-02-05", -1000),
        entry("2026-02-20", -9000),
        entry("2026-03-05", -1500),
        entry("2026-03-10", 200000, Category.INCOME),
    ]
    result = compare_with_previous(entries, Month(2026, 3))
    assert (result.is_partial, result.through_day) == (True, 10)
    assert (result.current_cents, result.previous_cents) == (1500, 1000)
    assert result.categories[0].change_cents == 500


def test_a_finished_month_uses_all_of_the_month_before() -> None:
    entries = [entry("2026-02-28", -1000), entry("2026-03-05", -1500), entry("2026-04-02", -1)]
    result = compare_with_previous(entries, Month(2026, 3))
    assert not result.is_partial
    assert (result.current_cents, result.previous_cents) == (1500, 1000)


def test_first_month_has_nothing_to_compare_with() -> None:
    assert not compare_with_previous([entry("2026-03-05", -1500)], Month(2026, 3)).has_previous


def test_refunds_lower_spending_and_transfers_do_not_count() -> None:
    entries = [
        entry("2026-03-01", -5000),
        entry("2026-03-02", 2000),
        entry("2026-03-03", -90000, Category.TRANSFERS),
    ]
    assert compare_with_previous(entries, Month(2026, 3)).current_cents == 3000


def test_running_totals_cover_every_day_and_end_at_the_month_total() -> None:
    entries = [
        entry("2026-02-03", -1000),
        entry("2026-03-02", -5000),
        entry("2026-03-02", -500),
        entry("2026-03-04", 2000),
        entry("2026-03-05", 99999, Category.INCOME),
    ]
    result = compare_with_previous(entries, Month(2026, 3))
    assert result.current_running_cents == [0, 5500, 5500, 3500, 3500]
    assert result.current_running_cents[-1] == result.current_cents
    assert result.previous_running_cents == [0, 0] + [1000] * 26


def test_there_is_no_earlier_line_without_an_earlier_month() -> None:
    result = compare_with_previous([entry("2026-03-05", -1500)], Month(2026, 3))
    assert result.previous_running_cents == []


@given(st.lists(st.tuples(st.integers(1, 31), st.integers(-10_000, 10_000)), max_size=40))
def test_running_totals_always_add_up(rows: list[tuple[int, int]]) -> None:
    entries = [entry(f"2026-03-{day:02d}", cents) for day, cents in rows]
    totals = running_totals(entries, date(2026, 3, 1), date(2026, 3, 31))
    assert len(totals) == 31
    assert totals[-1] == -sum(cents for _, cents in rows)


def test_typical_month_averages_the_last_three_full_months() -> None:
    entries = [
        entry("2025-12-01", -999999),
        entry("2026-01-02", -3000),
        entry("2026-02-02", -6000),
        entry("2026-03-02", -9000),
        entry("2026-04-02", -50000),
    ]
    typical = typical_month(entries)
    assert typical.months == 3
    assert typical.by_category == {Category.GROCERIES: 6000}


def test_typical_month_treats_each_account_on_its_own() -> None:
    chequing = [entry(f"2026-0{m}-0{d}", -1000) for m in range(1, 5) for d in (1, 2)]
    card = [
        entry("2026-03-01", -7000, Category.DINING, "card"),
        entry("2026-03-30", -1000, Category.DINING, "card"),
    ]
    assert typical_month(chequing + card).by_category == {
        Category.GROCERIES: 2000,
        Category.DINING: 8000,
    }


def test_a_few_weeks_of_data_are_scaled_up_and_marked() -> None:
    typical = typical_month([entry("2026-03-10", -1000), entry("2026-03-19", -1000)])
    assert typical.months == 0
    assert typical.total_cents == 6083


def test_an_account_that_stopped_long_ago_is_left_out() -> None:
    old = [entry("2025-01-01", -5000, account="old"), entry("2025-01-31", -5000, account="old")]
    new = [entry("2026-01-01", -1000), entry("2026-01-31", -1000)]
    assert typical_month(old + new).total_cents == 2000


def test_no_data() -> None:
    assert typical_month([]).total_cents == 0


def test_monthly_totals_need_every_account_from_the_start_of_the_month() -> None:
    def entry(account: str, day: date, cents: int, category: str) -> Entry:
        return Entry(account, day, "X", cents, category)

    pay = [entry("bank", date(2026, m, 1), 200_000, Category.INCOME) for m in (1, 2, 3)]
    moved = entry("bank", date(2026, 2, 5), -50_000, Category.TRANSFERS)
    card = [entry("card", date(2026, m, 2), -30_000, Category.DINING) for m in (2, 3)]
    found = monthly_totals([*pay, moved, *card])
    assert [(str(m.month), m.in_cents, m.out_cents, m.kept_cents) for m in found] == [
        ("2026-02", 200_000, 30_000, 170_000),
        ("2026-03", 200_000, 30_000, 170_000),
    ]
    assert [m.is_partial for m in found] == [False, True]
    assert monthly_totals([]) == []
