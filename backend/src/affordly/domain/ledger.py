from dataclasses import dataclass
from datetime import date

from affordly.domain.categories import NOT_SPENDING, Category


@dataclass(frozen=True)
class Entry:
    """The part of a transaction that calculations need. Negative amounts are money out."""

    account_id: str
    posted_on: date
    merchant: str
    amount_cents: int
    category: Category

    @property
    def is_spending(self) -> bool:
        return self.category not in NOT_SPENDING

    @property
    def spent_cents(self) -> int:
        """Money out as a positive number. A refund is negative, so it lowers the total."""
        return -self.amount_cents
