"""What a person has, what they owe, and how much of it is there to spend."""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from enum import StrEnum


class AccountKind(StrEnum):
    CHEQUING = "chequing"
    SAVINGS = "savings"
    TFSA = "tfsa"
    FHSA = "fhsa"
    RRSP = "rrsp"
    INVESTMENT = "investment"
    CREDIT_CARD = "credit_card"
    LOAN = "loan"


OWED = frozenset({AccountKind.CREDIT_CARD, AccountKind.LOAN})
INVESTABLE = frozenset(
    {AccountKind.TFSA, AccountKind.FHSA, AccountKind.RRSP, AccountKind.INVESTMENT}
)


@dataclass(frozen=True)
class Balance:
    """For a card or a loan, the amount is what is owed."""

    kind: AccountKind
    cents: int
    updated_on: date
    is_spendable: bool


@dataclass(frozen=True)
class SpendingMoney:
    cash_cents: int
    card_debt_cents: int
    updated_on: date


def total_owned(balances: Iterable[Balance]) -> int:
    return sum(balance.cents for balance in balances if balance.kind not in OWED)


def total_spendable(balances: Iterable[Balance]) -> int:
    return total_owned(balance for balance in balances if balance.is_spendable)


def total_owed(balances: Iterable[Balance]) -> int:
    return sum(balance.cents for balance in balances if balance.kind in OWED)


def spending_money(balances: Iterable[Balance]) -> SpendingMoney | None:
    """Money the person said they spend from, and the card bills it has to cover.

    None if no such account has a balance. A loan is paid over years, so it is left out.
    """
    balances = list(balances)
    cash = [b for b in balances if b.is_spendable and b.kind not in OWED]
    cards = [b for b in balances if b.kind is AccountKind.CREDIT_CARD]
    if not cash:
        return None
    return SpendingMoney(
        cash_cents=sum(b.cents for b in cash),
        card_debt_cents=sum(b.cents for b in cards),
        updated_on=min(b.updated_on for b in [*cash, *cards]),
    )
