"""One month of bills and paydays, and what each pay has to cover before the next one."""

from collections.abc import Iterable, Iterator, Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from enum import StrEnum
from itertools import pairwise

from affordly.domain.categories import Category
from affordly.domain.ledger import Entry, rejoin
from affordly.domain.payments import PaymentPlan
from affordly.domain.periods import Month, PayFrequency, next_pay_on_or_after
from affordly.domain.recurring import RecurringCharge
from affordly.domain.upcoming import upcoming_bills

LONGEST_WAIT_FOR_PAY = 35
# A payday moved for a weekend or a holiday comes a few days early. It is not due again.
EARLY_PAY_DAYS = 4


class EventKind(StrEnum):
    BILL = "bill"
    PAY = "pay"


@dataclass(frozen=True)
class Event:
    day: date
    kind: EventKind
    name: str
    amount_cents: int
    is_done: bool
    """Seen in a statement. Otherwise it is what we expect."""
    is_estimate: bool


@dataclass(frozen=True)
class RegularPay:
    amount_cents: int
    frequency: PayFrequency
    known_date: date


@dataclass(frozen=True)
class PayStretch:
    """From one payday to the day before the next."""

    start: date
    end: date
    pay_cents: int
    bills_cents: int

    @property
    def left_cents(self) -> int:
        return self.pay_cents - self.bills_cents


@dataclass(frozen=True)
class MoneyCalendar:
    month: Month
    events: list[Event]
    stretches: list[PayStretch]


def money_calendar(
    entries: Sequence[Entry],
    plan: PaymentPlan,
    recurring: Sequence[RecurringCharge],
    pay: RegularPay | None,
    month: Month,
    today: date,
) -> MoneyCalendar:
    known_through = max((entry.posted_on for entry in entries), default=today - timedelta(days=1))
    # The pay before this month may still have to cover its first bills.
    start = month.first - timedelta(days=LONGEST_WAIT_FOR_PAY)
    end = month.last + timedelta(days=LONGEST_WAIT_FOR_PAY)
    # What fell due after the newest statement is still shown, even if the day has passed.
    ahead = max(start, min(today, known_through + timedelta(days=1)))
    events = [
        *_seen(entries, recurring, start, end),
        *(
            Event(
                bill.due,
                EventKind.BILL,
                bill.name,
                bill.amount_cents,
                is_done=False,
                is_estimate=bill.is_estimate,
            )
            for bill in upcoming_bills(plan, recurring, ahead, end)
        ),
        *(_expected_pay(entries, pay, ahead, end) if pay else ()),
    ]
    events.sort(key=lambda event: (event.day, event.kind != EventKind.PAY, -event.amount_cents))
    return MoneyCalendar(
        month,
        [event for event in events if month.first <= event.day <= month.last],
        [
            stretch
            for stretch in _stretches(events)
            if stretch.start <= month.last and stretch.end >= max(month.first, today)
        ],
    )


def _seen(
    entries: Iterable[Entry], recurring: Iterable[RecurringCharge], start: date, end: date
) -> Iterator[Event]:
    bills = {charge.merchant for charge in recurring if charge.is_active}
    for entry in rejoin(entries, with_owed=True):
        if not start <= entry.posted_on <= end:
            continue
        if entry.category == Category.PAY and entry.amount_cents > 0:
            kind, cents = EventKind.PAY, entry.amount_cents
        elif entry.merchant in bills and entry.is_spending and entry.spent_cents > 0:
            kind, cents = EventKind.BILL, entry.spent_cents
        else:
            continue
        yield Event(entry.posted_on, kind, entry.merchant, cents, is_done=True, is_estimate=False)


def _expected_pay(
    entries: Iterable[Entry], pay: RegularPay, start: date, end: date
) -> Iterator[Event]:
    paid = [e.posted_on for e in entries if e.category == Category.PAY and e.amount_cents > 0]
    if paid:
        start = max(start, max(paid) + timedelta(days=EARLY_PAY_DAYS + 1))
    day = next_pay_on_or_after(pay.known_date, pay.frequency, start)
    while day <= end:
        yield Event(day, EventKind.PAY, "", pay.amount_cents, is_done=False, is_estimate=True)
        day = next_pay_on_or_after(pay.known_date, pay.frequency, day + timedelta(days=1))


def _stretches(events: Sequence[Event]) -> Iterator[PayStretch]:
    paydays = sorted({event.day for event in events if event.kind is EventKind.PAY})
    for start, following in pairwise(paydays):
        within = [event for event in events if start <= event.day < following]
        yield PayStretch(
            start,
            following - timedelta(days=1),
            sum(event.amount_cents for event in within if event.kind is EventKind.PAY),
            sum(event.amount_cents for event in within if event.kind is EventKind.BILL),
        )
