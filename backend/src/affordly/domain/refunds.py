"""Things that went back to the shop, and the money that should follow."""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, timedelta

WAIT_FOR_SHOP = timedelta(days=120)
LATE_AFTER_DAYS = 14
"""Most shops take a week or two. After that it is fair to ask."""


@dataclass(frozen=True)
class Returned:
    id: str
    merchant: str
    amount_cents: int
    bought_on: date


@dataclass(frozen=True)
class MoneyBack:
    id: str
    posted_on: date
    description: str
    merchant: str
    amount_cents: int


def is_late(asked_on: date, as_of: date) -> bool:
    return (as_of - asked_on).days >= LATE_AFTER_DAYS


def match_refunds(
    returned: Iterable[Returned], money_in: Iterable[MoneyBack]
) -> dict[str, MoneyBack]:
    """The deposit that looks like each refund: the exact amount, and best from the same shop.

    Each deposit answers for one return only.
    """
    left = sorted(money_in, key=lambda deposit: (deposit.posted_on, deposit.id))
    pairs = [
        (deposit.merchant != item.merchant, place, item, deposit)
        for item in sorted(returned, key=lambda item: (item.bought_on, item.id))
        for place, deposit in enumerate(left)
        if deposit.amount_cents == item.amount_cents
        and item.bought_on <= deposit.posted_on <= item.bought_on + WAIT_FOR_SHOP
    ]
    found: dict[str, MoneyBack] = {}
    taken: set[str] = set()
    for _, _, item, deposit in sorted(pairs, key=lambda pair: pair[:2]):
        if item.id not in found and deposit.id not in taken:
            found[item.id] = deposit
            taken.add(deposit.id)
    return found
