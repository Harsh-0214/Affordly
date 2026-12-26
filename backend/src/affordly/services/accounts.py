"""Balances a person keeps up to date themselves. Imports live in the ledger."""

import uuid
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from affordly.domain.accounts import AccountKind, Balance
from affordly.errors import AppError, not_found
from affordly.models import Account
from affordly.services.ledger import check_room_for_account, list_accounts


@dataclass(frozen=True)
class AccountDetails:
    name: str
    kind: AccountKind
    balance_cents: int
    is_spendable: bool


def balances(accounts: Sequence[Account]) -> list[Balance]:
    return [
        Balance(AccountKind(a.kind), a.balance_cents, a.balance_updated_on, a.is_spendable)
        for a in accounts
        if a.balance_cents is not None and a.balance_updated_on is not None
    ]


def use_statement_balance(account: Account, cents: int, as_of: date) -> bool:
    """Take the balance printed on a statement, unless we already have one at least as recent."""
    if account.balance_updated_on is not None and account.balance_updated_on >= as_of:
        return False
    account.balance_cents = cents
    account.balance_updated_on = as_of
    return True


async def save_account(
    session: AsyncSession,
    user_id: uuid.UUID,
    details: AccountDetails,
    today: date,
    account_id: uuid.UUID | None = None,
) -> None:
    """Add an account, or change the one with the given ID."""
    existing = await list_accounts(session, user_id)
    if account_id is None:
        check_room_for_account(existing)
        account = Account(id=uuid.uuid4(), user_id=user_id)
        session.add(account)
    else:
        found = next((account for account in existing if account.id == account_id), None)
        if found is None:
            raise not_found("account")
        account = found
    name_taken = AppError(
        422, "name_taken", "You already have an account with that name. Edit that one instead."
    )
    if any(a.name.lower() == details.name.lower() and a.id != account.id for a in existing):
        raise name_taken
    account.name = details.name
    account.kind = details.kind
    account.balance_cents = details.balance_cents
    account.balance_updated_on = today
    account.is_spendable = details.is_spendable
    try:
        await session.flush()
    except IntegrityError as exc:
        # The same name was saved by another request at the same moment.
        raise name_taken from exc
