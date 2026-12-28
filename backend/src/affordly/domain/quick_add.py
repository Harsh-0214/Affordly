"""What a person most likely wants to add by hand, so it takes a tap and not a form."""

from collections import Counter, defaultdict
from collections.abc import Collection, Sequence
from dataclasses import dataclass
from datetime import date, timedelta

from affordly.domain.categories import Category
from affordly.domain.ledger import Entry, rejoin

WINDOW = timedelta(days=90)
MOST_USUALS = 6


@dataclass(frozen=True)
class Usual:
    """A shop they go to often, with what it costs most of the time."""

    merchant: str
    category: str
    amount_cents: int
    times: int


@dataclass(frozen=True)
class QuickAdd:
    usuals: list[Usual]
    categories: list[str]
    """The ones they use, most often first."""
    account_id: str | None
    """Where they spend from most."""


def quick_add(entries: Sequence[Entry], bills: Collection[str], as_of: date) -> QuickAdd:
    lately = [
        entry
        for entry in rejoin(entries, with_owed=True)
        if entry.posted_on > as_of - WINDOW and entry.is_spending and entry.amount_cents < 0
    ]
    by_shop: dict[str, list[Entry]] = defaultdict(list)
    for entry in lately:
        # Bills come from the bank by themselves, so nobody types those in.
        if entry.merchant not in bills:
            by_shop[entry.merchant].append(entry)
    usuals = [_usual(merchant, visits) for merchant, visits in by_shop.items() if len(visits) > 1]
    categories = Counter(
        entry.category for entry in lately if entry.category != Category.UNCATEGORIZED
    )
    accounts = Counter(entry.account_id for entry in lately).most_common(1)
    return QuickAdd(
        usuals=sorted(usuals, key=lambda usual: (-usual.times, usual.merchant))[:MOST_USUALS],
        categories=[category for category, _ in categories.most_common()],
        account_id=accounts[0][0] if accounts else None,
    )


def _usual(merchant: str, visits: Sequence[Entry]) -> Usual:
    """The price paid most often, and the newest of those when none stands out."""
    newest_first = sorted(visits, key=lambda entry: entry.posted_on, reverse=True)
    prices = Counter(entry.spent_cents for entry in newest_first)
    return Usual(
        merchant=merchant,
        category=newest_first[0].category,
        amount_cents=prices.most_common(1)[0][0],
        times=len(visits),
    )
