"""Find charges that repeat on a steady rhythm for a steady amount."""

from collections import defaultdict
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal
from enum import StrEnum
from itertools import pairwise
from statistics import median_low

from affordly.domain.categories import Category
from affordly.domain.ledger import Entry, rejoin
from affordly.domain.money import round_cents
from affordly.domain.periods import add_months


class Rhythm(StrEnum):
    WEEKLY = "weekly"
    BIWEEKLY = "biweekly"
    MONTHLY = "monthly"
    QUARTERLY = "quarterly"
    YEARLY = "yearly"


@dataclass(frozen=True)
class _Window:
    shortest: int
    longest: int
    charges_needed: int
    per_year: int


_WINDOWS = {
    Rhythm.WEEKLY: _Window(6, 8, 4, 52),
    Rhythm.BIWEEKLY: _Window(12, 16, 4, 26),
    Rhythm.MONTHLY: _Window(26, 35, 3, 12),
    Rhythm.QUARTERLY: _Window(85, 97, 3, 4),
    Rhythm.YEARLY: _Window(355, 376, 2, 1),
}
_STEADY_PERCENT = 25
_BILL_PERCENT = 60
_VARIABLE_BILLS = frozenset({Category.UTILITIES, Category.HOUSING, Category.INSURANCE})


@dataclass(frozen=True)
class RecurringCharge:
    merchant: str
    category: str
    rhythm: Rhythm
    latest_cents: int
    monthly_cents: int
    charge_count: int
    last_charged: date
    next_expected: date
    is_active: bool
    previous_cents: int | None

    @property
    def increase_cents(self) -> int:
        """How much the price went up at its last change, for charges with a fixed price."""
        return self.latest_cents - self.previous_cents if self.previous_cents is not None else 0


def find_recurring(entries: Iterable[Entry], as_of: date) -> list[RecurringCharge]:
    by_merchant: dict[str, list[Entry]] = defaultdict(list)
    # The bank takes the whole bill, whoever pays part of it back.
    for entry in rejoin(entries, with_owed=True):
        if entry.is_spending and entry.amount_cents < 0:
            by_merchant[entry.merchant].append(entry)
    found = [
        charge
        for merchant, charges in by_merchant.items()
        if (charge := _detect(merchant, sorted(charges, key=lambda e: e.posted_on), as_of))
    ]
    return sorted(found, key=lambda c: (not c.is_active, -c.monthly_cents, c.merchant))


def _detect(merchant: str, charges: Sequence[Entry], as_of: date) -> RecurringCharge | None:
    if len(charges) < 2:
        return None
    gaps = [(later.posted_on - earlier.posted_on).days for earlier, later in pairwise(charges)]
    typical_gap = median_low(gaps)
    match = next(
        ((r, w) for r, w in _WINDOWS.items() if w.shortest <= typical_gap <= w.longest), None
    )
    if match is None:
        return None
    rhythm, window = match
    off_rhythm = sum(not window.shortest <= gap <= window.longest for gap in gaps)
    if len(charges) < window.charges_needed or off_rhythm * 4 > len(gaps):
        return None

    latest = charges[-1]
    amounts = [charge.spent_cents for charge in charges]
    middle = median_low(amounts)
    allowed = _BILL_PERCENT if latest.category in _VARIABLE_BILLS else _STEADY_PERCENT
    if any(abs(amount - middle) * 100 > middle * allowed for amount in amounts):
        return None

    next_expected = next_charge_date(latest.posted_on, rhythm)
    return RecurringCharge(
        merchant=merchant,
        category=latest.category,
        rhythm=rhythm,
        latest_cents=latest.spent_cents,
        monthly_cents=_per_month(latest.spent_cents, window.per_year),
        charge_count=len(charges),
        last_charged=latest.posted_on,
        next_expected=next_expected,
        is_active=as_of <= next_expected + timedelta(days=window.longest // 3),
        previous_cents=_price_before_last_change(amounts),
    )


def charges_a_month(rhythm: Rhythm) -> int:
    """At least one, so read it together with the rhythm for bills that come less often."""
    return max(round(_WINDOWS[rhythm].per_year / 12), 1)


def charges_a_year(rhythm: Rhythm) -> int:
    return _WINDOWS[rhythm].per_year


def _per_month(cents: int, per_year: int) -> int:
    return round_cents(Decimal(cents) * per_year / 12)


def next_charge_date(last: date, rhythm: Rhythm) -> date:
    match rhythm:
        case Rhythm.WEEKLY:
            return last + timedelta(days=7)
        case Rhythm.BIWEEKLY:
            return last + timedelta(days=14)
        case Rhythm.MONTHLY:
            return add_months(last, 1)
        case Rhythm.QUARTERLY:
            return add_months(last, 3)
        case Rhythm.YEARLY:
            return add_months(last, 12)


def _price_before_last_change(amounts: Sequence[int]) -> int | None:
    """Only counts as a price change if the old price had held for at least two charges.

    Bills that differ every time, such as electricity, therefore never report a change.
    """
    latest = amounts[-1]
    changed_at = next((i for i in range(len(amounts) - 1, -1, -1) if amounts[i] != latest), None)
    if changed_at is None or changed_at == 0 or amounts[changed_at] != amounts[changed_at - 1]:
        return None
    return amounts[changed_at]


def due_between(
    charges: Iterable[RecurringCharge], start: date, end: date, *, data_through: date
) -> int:
    """Total of known charges due from start to end, including any that are late."""
    total = 0
    for charge in charges:
        if not charge.is_active:
            continue
        due = charge.next_expected
        while due <= end:
            is_late = due <= data_through
            if due >= start or is_late:
                total += charge.latest_cents
            due = next_charge_date(due, charge.rhythm)
    return total
