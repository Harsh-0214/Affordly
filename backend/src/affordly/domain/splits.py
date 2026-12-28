"""One purchase in several parts: groceries and a gift on one receipt, or a dinner for friends."""

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import date, timedelta

from affordly.domain.categories import MONEY_IN, Category

MAX_PARTS = 10
WAIT_FOR_FRIEND = timedelta(days=90)
# Money from a friend arrives as one of these until somebody says what it was.
FROM_A_FRIEND = frozenset({Category.UNCATEGORIZED, Category.INCOME})


class SplitError(ValueError):
    """The message is for the person."""


@dataclass(frozen=True)
class Part:
    amount_cents: int
    """Always above zero. The purchase itself says it was money out."""
    category: str
    owed_by: str | None = None
    """The friend who pays this part back. It is then not the person's own spending."""


def own_part(amount_cents: int, category: str) -> Part:
    return Part(amount_cents, category)


def owed_part(amount_cents: int, owed_by: str) -> Part:
    return Part(amount_cents, Category.TRANSFERS, owed_by)


def check_split(purchase_cents: int, parts: Sequence[Part]) -> None:
    """`purchase_cents` as the bank has it, so money out is below zero."""
    if purchase_cents >= 0:
        raise SplitError("Only money you paid can be split.")
    if len(parts) == 1 and parts[0].owed_by is None:
        raise SplitError("Split it into two parts or more.")
    if any(part.category in MONEY_IN | {Category.UNCATEGORIZED} for part in parts):
        raise SplitError("Pick what each part was for.")
    if sum(part.amount_cents for part in parts) != -purchase_cents:
        raise SplitError("The parts have to add up to the whole purchase.")


def main_category(parts: Sequence[Part]) -> str:
    """What the purchase was mostly for, leaving out what friends pay back."""
    own = [part for part in parts if part.owed_by is None] or parts
    return max(own, key=lambda part: part.amount_cents).category


@dataclass(frozen=True)
class Owed:
    id: str
    owed_by: str
    amount_cents: int
    bought_on: date
    merchant: str


@dataclass(frozen=True)
class Deposit:
    id: str
    posted_on: date
    description: str
    merchant: str
    amount_cents: int


def match_deposits(owed: Iterable[Owed], deposits: Iterable[Deposit]) -> dict[str, Deposit]:
    """The money that looks like each friend paying back: the exact amount, not long after.

    One with the friend's name on it is the best match. Each deposit answers for one debt only,
    and money back from the same shop is a refund.
    """
    left = sorted(deposits, key=lambda deposit: (deposit.posted_on, deposit.id))
    pairs = [
        (debt.owed_by.casefold() not in deposit.description.casefold(), place, debt, deposit)
        for debt in sorted(owed, key=lambda debt: (debt.bought_on, debt.id))
        for place, deposit in enumerate(left)
        if deposit.amount_cents == debt.amount_cents
        and deposit.merchant != debt.merchant
        and debt.bought_on <= deposit.posted_on <= debt.bought_on + WAIT_FOR_FRIEND
    ]
    found: dict[str, Deposit] = {}
    taken: set[str] = set()
    for _, _, debt, deposit in sorted(pairs, key=lambda pair: pair[:2]):
        if debt.id not in found and deposit.id not in taken:
            found[debt.id] = deposit
            taken.add(deposit.id)
    return found
