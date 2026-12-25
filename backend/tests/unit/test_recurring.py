from datetime import date, timedelta

from runway.domain.categories import Category
from runway.domain.ledger import Entry
from runway.domain.periods import add_months
from runway.domain.recurring import Rhythm, find_recurring

START = date(2026, 1, 31)


def charges(
    amounts: list[int], days: list[date], category: Category = Category.SUBSCRIPTIONS
) -> list[Entry]:
    return [
        Entry("a", day, "NETFLIX.COM", -cents, category)
        for day, cents in zip(days, amounts, strict=True)
    ]


def monthly(count: int) -> list[date]:
    return [add_months(START, i) for i in range(count)]


def test_monthly_charge_at_month_end() -> None:
    [found] = find_recurring(charges([1899] * 4, monthly(4)), date(2026, 5, 2))
    assert found.rhythm is Rhythm.MONTHLY
    assert found.next_expected == date(2026, 5, 30)
    assert found.is_active
    assert found.increase_cents == 0


def test_price_increase_is_reported() -> None:
    [found] = find_recurring(charges([1899, 1899, 1899, 2099], monthly(4)), date(2026, 5, 2))
    assert found.increase_cents == 200
    assert found.latest_cents == 2099


def test_bills_that_vary_are_found_but_never_called_a_price_increase() -> None:
    bills = charges([6100, 7400, 6900, 7100], monthly(4), Category.UTILITIES)
    [found] = find_recurring(bills, date(2026, 5, 2))
    assert found.increase_cents == 0


def test_a_charge_that_stopped_is_not_active() -> None:
    [found] = find_recurring(charges([1899] * 3, monthly(3)), date(2026, 6, 30))
    assert not found.is_active


def test_weekly_charge_is_converted_to_a_monthly_cost() -> None:
    days = [START + timedelta(days=7 * i) for i in range(5)]
    [found] = find_recurring(charges([1200] * 5, days), days[-1])
    assert found.rhythm is Rhythm.WEEKLY
    assert found.monthly_cents == 5200


def test_yearly_charge_needs_only_two() -> None:
    days = [date(2025, 2, 1), date(2026, 2, 1)]
    [found] = find_recurring(charges([9900, 9900], days), date(2026, 3, 1))
    assert found.rhythm is Rhythm.YEARLY
    assert found.monthly_cents == 825


def test_ordinary_shopping_is_not_recurring() -> None:
    irregular = [START + timedelta(days=d) for d in (0, 3, 19, 24, 60)]
    assert find_recurring(charges([500] * 5, irregular), date(2026, 5, 1)) == []
    assert find_recurring(charges([500, 2500, 900, 4000], monthly(4)), date(2026, 5, 1)) == []
    assert find_recurring(charges([1899] * 2, monthly(2)), date(2026, 3, 1)) == []


def test_income_and_transfers_are_ignored() -> None:
    assert find_recurring(charges([1] * 4, monthly(4), Category.TRANSFERS), START) == []
