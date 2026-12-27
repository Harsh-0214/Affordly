from datetime import date

from affordly.domain.categories import Category
from affordly.domain.ledger import Entry
from affordly.domain.money_calendar import EventKind, MoneyCalendar, RegularPay, money_calendar
from affordly.domain.payments import Payment, PaymentFrequency, plan_payments
from affordly.domain.periods import Month, PayFrequency
from affordly.domain.recurring import find_recurring

TODAY = date(2026, 4, 10)
PAY = RegularPay(200_000, PayFrequency.BIWEEKLY, date(2026, 4, 3))


def entry(day: date, name: str, cents: int, category: str = Category.SUBSCRIPTIONS) -> Entry:
    return Entry("a", day, name, cents, category)


STATEMENT = [
    *(entry(date(2026, month, 5), "NETFLIX", -2_099) for month in (1, 2, 3, 4)),
    *(entry(date(2026, month, 20), "GYM", -5_000, Category.HEALTH) for month in (1, 2, 3)),
    entry(date(2026, 4, 3), "NORTHSHORE", 200_000, Category.PAY),
    entry(date(2026, 4, 8), "TIM HORTONS", -400, Category.DINING),
]


def calendar(
    month: Month,
    entries: list[Entry] = STATEMENT,
    pay: RegularPay | None = PAY,
    payments: tuple[Payment, ...] = (),
    today: date = TODAY,
) -> MoneyCalendar:
    recurring = find_recurring(entries, max(e.posted_on for e in entries)) if entries else []
    plan = plan_payments(payments, recurring, today)
    return money_calendar(entries, plan, recurring, pay, month, today)


def days(found: MoneyCalendar) -> list[tuple[int, str, str, bool]]:
    return [(e.day.day, e.kind.value, e.name, e.is_done) for e in found.events]


def test_what_is_done_and_what_is_to_come() -> None:
    found = calendar(Month(2026, 4))
    assert days(found) == [
        (3, "pay", "NORTHSHORE", True),
        (5, "bill", "NETFLIX", True),
        (17, "pay", "", False),
        (20, "bill", "GYM", False),
    ]


def test_what_each_pay_has_to_cover() -> None:
    first, second = calendar(Month(2026, 4)).stretches
    assert (first.start, first.end) == (date(2026, 4, 3), date(2026, 4, 16))
    assert (first.pay_cents, first.bills_cents, first.left_cents) == (200_000, 2_099, 197_901)
    assert (second.start, second.end, second.bills_cents) == (
        date(2026, 4, 17),
        date(2026, 4, 30),
        5_000,
    )


def test_the_pay_before_a_month_covers_its_first_bills() -> None:
    may = calendar(Month(2026, 5))
    assert may.events[0].day.month == 5
    first = may.stretches[0]
    assert (first.start, first.end) == (date(2026, 5, 1), date(2026, 5, 14))
    june = calendar(Month(2026, 6)).stretches[0]
    assert (june.start, june.end, june.bills_cents) == (
        date(2026, 5, 29),
        date(2026, 6, 11),
        2_099,
    )


def test_a_later_month_with_a_yearly_bill() -> None:
    dues = Payment("1", "Dues", 9_900, PaymentFrequency.YEARLY, date(2025, 6, 30))
    found = calendar(Month(2026, 6), payments=(dues,))
    assert [day for day, *_ in days(found)] == [5, 12, 20, 26, 30]
    assert found.events[-1].name == "Dues"
    assert not found.events[-1].is_estimate


def test_days_after_the_newest_statement_are_still_shown() -> None:
    found = calendar(Month(2026, 4), today=date(2026, 4, 25))
    assert (20, "bill", "GYM", False) in days(found)
    assert (17, "pay", "", False) in days(found)


def test_pay_that_came_early_is_not_due_again() -> None:
    early = [*STATEMENT, entry(date(2026, 4, 15), "NORTHSHORE", 200_000, Category.PAY)]
    paydays = [e.day.day for e in calendar(Month(2026, 4), early).events if e.kind is EventKind.PAY]
    assert paydays == [3, 15]


def test_without_pay_or_statements() -> None:
    assert calendar(Month(2026, 4), pay=None).stretches == []
    found = calendar(Month(2026, 4), entries=[])
    assert days(found) == [(17, "pay", "", False)]
    assert calendar(Month(2026, 4), entries=[], pay=None).events == []
