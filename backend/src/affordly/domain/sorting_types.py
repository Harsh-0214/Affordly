"""What the sorter knows about a row. It sits apart so every step can use it."""

from dataclasses import dataclass
from datetime import date

from affordly.domain.accounts import AccountKind


@dataclass(frozen=True)
class Row:
    id: str
    account_id: str
    kind: AccountKind
    posted_on: date
    description: str
    merchant: str
    amount_cents: int
