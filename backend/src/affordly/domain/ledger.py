from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass, replace
from datetime import date
from enum import StrEnum

from affordly.domain.categories import NOT_SPENDING


class Rating(StrEnum):
    """What a person thinks of one purchase, looking back."""

    GOOD = "good"
    BAD = "bad"


@dataclass(frozen=True)
class Entry:
    """The part of a transaction that calculations need. Negative amounts are money out."""

    account_id: str
    posted_on: date
    merchant: str
    amount_cents: int
    category: str
    split_id: str | None = None
    """The same for every part of one purchase that was split. None for a purchase left whole."""
    verdict: str | None = None

    @property
    def is_spending(self) -> bool:
        return self.category not in NOT_SPENDING

    @property
    def spent_cents(self) -> int:
        """Money out as a positive number. A refund is negative, so it lowers the total."""
        return -self.amount_cents


def rejoin(entries: Iterable[Entry], *, with_owed: bool = False) -> list[Entry]:
    """One entry for each visit to a shop, under the category that took the most of it.

    Adding up can use the parts of a split purchase as they are. Counting visits, or reading what
    a bill comes to, needs the purchase back in one piece. Without `with_owed` it is only what the
    person spent themselves, so a purchase that friends pay back in full is left out.
    """
    whole: list[Entry] = []
    split: dict[str, list[Entry]] = defaultdict(list)
    for entry in entries:
        if entry.split_id is None:
            whole.append(entry)
        else:
            split[entry.split_id].append(entry)
    for parts in split.values():
        own = [part for part in parts if part.is_spending]
        counted = parts if with_owed else own
        if counted:
            most = max(own or parts, key=lambda part: part.spent_cents)
            whole.append(replace(most, amount_cents=sum(part.amount_cents for part in counted)))
    return whole
