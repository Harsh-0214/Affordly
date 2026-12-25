from datetime import date

from affordly.domain.categories import Category
from affordly.domain.payments import Payment, PaymentFrequency, plan_payments
from affordly.domain.recurring import RecurringCharge, Rhythm
from affordly.domain.upcoming import upcoming_bills

TODAY = date(2026, 3, 20)
END = date(2026, 4, 19)


def charge(
    name: str, cents: int, rhythm: Rhythm, due: date, active: bool = True
) -> RecurringCharge:
    return RecurringCharge(
        name, Category.UTILITIES, rhythm, cents, cents, 4, TODAY, due, active, None
    )


def listed(payments: list[Payment], charges: list[RecurringCharge]) -> list[tuple[str, date]]:
    plan = plan_payments(payments, charges, TODAY)
    return [(bill.name, bill.due) for bill in upcoming_bills(plan, charges, TODAY, END)]


def test_bills_are_listed_soonest_first_and_repeat() -> None:
    dues = Payment("1", "Dues", 1_000, PaymentFrequency.BIWEEKLY, date(2026, 3, 25))
    phone = charge("PHONE", 5_000, Rhythm.MONTHLY, date(2026, 4, 2))
    assert listed([dues], [phone]) == [
        ("Dues", date(2026, 3, 25)),
        ("PHONE", date(2026, 4, 2)),
        ("Dues", date(2026, 4, 8)),
    ]


def test_a_date_already_gone_by_moves_to_the_next_one() -> None:
    assert listed([], [charge("PHONE", 5_000, Rhythm.MONTHLY, date(2026, 3, 15))]) == [
        ("PHONE", date(2026, 4, 15))
    ]


def test_stopped_charges_and_later_bills_are_left_out() -> None:
    stopped = charge("OLD", 5_000, Rhythm.MONTHLY, date(2026, 4, 2), active=False)
    later = Payment("1", "Insurance", 1_000, PaymentFrequency.YEARLY, date(2026, 4, 20))
    assert listed([later], [stopped]) == []


def test_a_bill_known_both_ways_is_listed_once() -> None:
    for frequency, rhythm in (
        (PaymentFrequency.MONTHLY, Rhythm.MONTHLY),
        (PaymentFrequency.YEARLY, Rhythm.YEARLY),
    ):
        due = date(2026, 4, 2)
        assert (
            len(
                listed(
                    [Payment("1", "Mine", 5_000, frequency, due)],
                    [charge("PHONE", 5_000, rhythm, due)],
                )
            )
            == 1
        )
