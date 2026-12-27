from datetime import date

from affordly.domain.categories import Category
from affordly.domain.ledger import Entry
from affordly.domain.periods import Month
from affordly.domain.spending import month_grid
from affordly.domain.watch import big_purchase, double_charge

MARCH = Month(2026, 3)


def spent(day: date, merchant: str, cents: int, category: str = Category.SHOPPING) -> Entry:
    return Entry("card", day, merchant, -cents, category)


def test_two_equal_charges_close_together_stand_out() -> None:
    first = spent(date(2026, 3, 4), "WINNERS", 5_000)
    second = spent(date(2026, 3, 5), "WINNERS", 5_000)
    assert double_charge([first, second], MARCH) == second
    assert double_charge([first, second], Month(2026, 4)) is None


def test_ordinary_repeats_are_not_double_charges() -> None:
    day = date(2026, 3, 4)
    coffee = [spent(day, "TIM HORTONS", 450)] * 2
    weekly = [spent(day, "METRO", 5_000), spent(date(2026, 3, 11), "METRO", 5_000)]
    person = [spent(day, "SAM", 5_000, Category.UNCATEGORIZED)] * 2
    refunded = [*[spent(day, "IKEA", 5_000)] * 2, spent(day, "IKEA", -5_000)]
    for entries in (coffee, weekly, person, refunded):
        assert double_charge(entries, MARCH) is None


def test_a_big_purchase_somewhere_new_stands_out() -> None:
    usual = [spent(date(2026, 2, 1 + n), "METRO", 4_000) for n in range(20)]
    big = spent(date(2026, 3, 9), "SOFA PLACE", 90_000)
    assert big_purchase([*usual, big], MARCH) == big
    assert big_purchase([big], MARCH) is None, "too little history to know what is usual"
    before = spent(date(2026, 2, 9), "SOFA PLACE", 90_000)
    assert big_purchase([*usual, before, big], MARCH) is None


def test_the_month_grid_keeps_quiet_months_and_adds_up() -> None:
    grid = month_grid(
        [
            spent(date(2026, 1, 5), "METRO", 3_000, Category.GROCERIES),
            spent(date(2026, 3, 5), "METRO", 4_000, Category.GROCERIES),
            spent(date(2026, 3, 6), "IKEA", 9_000),
            Entry("bank", date(2026, 3, 7), "PAY", 200_000, Category.INCOME),
            Entry("bank", date(2026, 3, 8), "VISA PAYMENT", -5_000, Category.TRANSFERS),
        ]
    )
    assert [str(month) for month in grid.months] == ["2026-01", "2026-02", "2026-03"]
    assert grid.rows == [
        (Category.SHOPPING, [0, 0, 9_000]),
        (Category.GROCERIES, [3_000, 0, 4_000]),
    ]
    assert grid.out_cents == [3_000, 0, 13_000]
    assert grid.in_cents == [0, 0, 200_000]
    assert month_grid([]).months == []
