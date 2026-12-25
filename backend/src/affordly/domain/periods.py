"""Calendar arithmetic. Every function takes dates in; none reads the clock."""

from calendar import monthrange
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import Decimal
from enum import StrEnum
from zoneinfo import ZoneInfo

from affordly.domain.money import round_cents

DAYS_PER_MONTH = Decimal(365) / Decimal(12)


class PayFrequency(StrEnum):
    WEEKLY = "weekly"
    BIWEEKLY = "biweekly"
    SEMIMONTHLY = "semimonthly"
    MONTHLY = "monthly"


PAYS_PER_YEAR = {
    PayFrequency.WEEKLY: 52,
    PayFrequency.BIWEEKLY: 26,
    PayFrequency.SEMIMONTHLY: 24,
    PayFrequency.MONTHLY: 12,
}


@dataclass(frozen=True, order=True)
class Month:
    year: int
    month: int

    @classmethod
    def of(cls, day: date) -> "Month":
        return cls(day.year, day.month)

    @classmethod
    def parse(cls, text: str) -> "Month":
        year, _, month = text.partition("-")
        first = date(int(year), int(month), 1)
        return cls(first.year, first.month)

    def shift(self, months: int) -> "Month":
        index = self.year * 12 + self.month - 1 + months
        return Month(index // 12, index % 12 + 1)

    @property
    def first(self) -> date:
        return date(self.year, self.month, 1)

    @property
    def days(self) -> int:
        return monthrange(self.year, self.month)[1]

    @property
    def last(self) -> date:
        return date(self.year, self.month, self.days)

    def __str__(self) -> str:
        return f"{self.year:04d}-{self.month:02d}"


def today_in(time_zone: str, now: datetime) -> date:
    if now.tzinfo is None:
        raise ValueError("now must include a time zone")
    return now.astimezone(ZoneInfo(time_zone)).date()


def add_months(day: date, months: int) -> date:
    """Move by whole months, keeping the day where possible (Jan 31 + 1 is Feb 28 or 29)."""
    target = Month.of(day).shift(months)
    return date(target.year, target.month, min(day.day, target.days))


def whole_months_between(start: date, end: date) -> int:
    """How many monthly steps fit between two dates. Zero if end is not after start."""
    months = (end.year - start.year) * 12 + end.month - start.month
    if months > 0 and add_months(start, months) > end:
        months -= 1
    return max(months, 0)


def monthly_pay(pay_cents: int, frequency: PayFrequency) -> int:
    return round_cents(Decimal(pay_cents) * PAYS_PER_YEAR[frequency] / 12)


def next_pay_on_or_after(known: date, frequency: PayFrequency, today: date) -> date:
    """Roll a known payday forward (or back) to the first one that is today or later."""
    if frequency in {PayFrequency.WEEKLY, PayFrequency.BIWEEKLY}:
        step = 7 if frequency is PayFrequency.WEEKLY else 14
        return today + timedelta(days=(known - today).days % step)
    paydays = {known.day}
    if frequency is PayFrequency.SEMIMONTHLY:
        paydays.add(known.day + 15 if known.day <= 15 else known.day - 15)
    candidates = [
        date(month.year, month.month, min(day, month.days))
        for month in (Month.of(today), Month.of(today).shift(1))
        for day in paydays
    ]
    return min(day for day in candidates if day >= today)
