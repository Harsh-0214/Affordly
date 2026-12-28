"""Everything that is paid again and again, and what it really comes to."""

from collections.abc import Collection, Iterable, Sequence
from dataclasses import dataclass
from datetime import date

from affordly.domain.categories import Category
from affordly.domain.ledger import Entry, rejoin
from affordly.domain.recurring import RecurringCharge, charges_a_year


@dataclass(frozen=True)
class Subscription:
    charge: RecurringCharge
    yearly_cents: int
    since: date
    """The first charge in the statements."""
    paid_cents: int
    """Everything paid since then."""
    rose_on: date | None
    """The first charge at a higher price, if the last change made it dearer."""
    is_need: bool

    @property
    def rise_yearly_cents(self) -> int:
        return max(self.charge.increase_cents, 0) * charges_a_year(self.charge.rhythm)


def subscriptions(
    entries: Sequence[Entry], recurring: Iterable[RecurringCharge], needs: Collection[str]
) -> list[Subscription]:
    """Dearest over a year first, those that stopped last."""
    paid: dict[str, list[Entry]] = {}
    for entry in rejoin(entries, with_owed=True):
        if entry.is_spending and entry.amount_cents < 0:
            paid.setdefault(entry.merchant, []).append(entry)
    found = [
        _look_at(charge, sorted(paid[charge.merchant], key=lambda e: e.posted_on), needs)
        for charge in recurring
    ]
    return sorted(found, key=lambda s: (not s.charge.is_active, -s.yearly_cents, s.charge.merchant))


def _look_at(
    charge: RecurringCharge, charges: Sequence[Entry], needs: Collection[str]
) -> Subscription:
    rose_on = None
    if charge.increase_cents > 0:
        for entry in reversed(charges):
            if entry.spent_cents != charge.latest_cents:
                break
            rose_on = entry.posted_on
    return Subscription(
        charge=charge,
        yearly_cents=charge.latest_cents * charges_a_year(charge.rhythm),
        since=charges[0].posted_on,
        paid_cents=sum(entry.spent_cents for entry in charges),
        rose_on=rose_on,
        is_need=charge.category in needs and charge.category != Category.UNCATEGORIZED,
    )
