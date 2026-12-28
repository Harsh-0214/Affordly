"""Single purchases that deserve a second look."""

from collections import defaultdict
from collections.abc import Sequence
from datetime import timedelta
from statistics import median

from affordly.domain.categories import Category
from affordly.domain.ledger import Entry, rejoin
from affordly.domain.periods import Month

# Two equal bus fares or coffees in a day are normal. Two equal larger charges often are not.
MIN_DOUBLE_CENTS = 2_000
MIN_BIG_CENTS = 20_000
TIMES_USUAL = 4
MIN_HISTORY = 20


def double_charge(entries: Sequence[Entry], month: Month) -> Entry | None:
    """The largest pair of equal charges from one shop, on one account, a day apart at most."""
    entries = rejoin(entries, with_owed=True)
    found: list[Entry] = []
    seen: dict[tuple[str, str, int], list[Entry]] = defaultdict(list)
    for entry in sorted(entries, key=lambda e: e.posted_on):
        # A shop we do not know may be a person, and equal payments to a person are common.
        if (
            not entry.is_spending
            or entry.spent_cents < MIN_DOUBLE_CENTS
            or entry.category == Category.UNCATEGORIZED
        ):
            continue
        same = seen[(entry.account_id, entry.merchant, entry.amount_cents)]
        if (
            same
            and entry.posted_on - same[-1].posted_on <= timedelta(days=1)
            and Month.of(entry.posted_on) == month
        ):
            found.append(entry)
        same.append(entry)
    refunded = {
        (e.account_id, e.merchant, -e.amount_cents)
        for e in entries
        if e.is_spending and e.amount_cents > 0
    }
    found = [e for e in found if (e.account_id, e.merchant, e.amount_cents) not in refunded]
    return max(found, key=lambda e: e.spent_cents, default=None)


def big_purchase(entries: Sequence[Entry], month: Month) -> Entry | None:
    """The largest purchase this month that is far above usual, from a shop not used before."""
    spending = [e for e in rejoin(entries) if e.is_spending and e.spent_cents > 0]
    if len(spending) < MIN_HISTORY:
        return None
    floor = max(MIN_BIG_CENTS, int(median(e.spent_cents for e in spending)) * TIMES_USUAL)
    known = {e.merchant for e in spending if Month.of(e.posted_on) < month}
    found = [
        e
        for e in spending
        if Month.of(e.posted_on) == month
        and e.spent_cents >= floor
        and e.merchant not in known
        # Someone who already rated it knows what it was.
        and e.verdict is None
    ]
    return max(found, key=lambda e: e.spent_cents, default=None)
