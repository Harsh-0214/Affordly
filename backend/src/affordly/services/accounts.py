"""Balances a person keeps up to date themselves. Imports live in the ledger."""

import uuid
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date

from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from affordly.domain.accounts import OWED, AccountKind, Balance
from affordly.errors import AppError, not_found
from affordly.models import Account, BalanceRecord
from affordly.services.ledger import check_room_for_account, list_accounts
from affordly.services.sorting import lock_sorting, resort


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


async def record_balance(session: AsyncSession, account: Account, cents: int, as_of: date) -> None:
    """Keep what the account held that day, so its page can show how it went."""
    await session.flush()
    row = insert(BalanceRecord).values(
        account_id=account.id, as_of=as_of, user_id=account.user_id, cents=cents
    )
    await session.execute(
        row.on_conflict_do_update(index_elements=["account_id", "as_of"], set_={"cents": cents})
    )


async def forget_balance(
    session: AsyncSession, user_id: uuid.UUID, account_id: uuid.UUID, day: date
) -> None:
    """Drop one earlier balance. The current one is changed by editing the account."""
    account = await session.scalar(
        select(Account)
        .where(Account.id == account_id, Account.user_id == user_id)
        .with_for_update()
    )
    if account is None:
        raise not_found("account")
    if account.balance_updated_on == day:
        raise AppError(
            422, "current_balance", "That is your balance now. Edit the account to change it."
        )
    removed = await session.scalars(
        delete(BalanceRecord)
        .where(
            BalanceRecord.account_id == account_id,
            BalanceRecord.user_id == user_id,
            BalanceRecord.as_of == day,
        )
        .returning(BalanceRecord.as_of)
    )
    if removed.one_or_none() is None:
        raise not_found("balance")


async def use_statement_balance(
    session: AsyncSession, account: Account, cents: int, as_of: date
) -> bool:
    """Take the balance printed on a statement, unless we already have one at least as recent.

    An older one still tells how the account was doing back then, so it is recorded either way.
    """
    if account.balance_updated_on != as_of:
        await record_balance(session, account, cents, as_of)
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
    await lock_sorting(session, user_id)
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
    # A new name says nothing about the balance, so an old one is not passed off as today's.
    # Saving with no change at all does: it is how a person says that it is still right.
    renamed = (account.name, account.kind, account.is_spendable) != (
        details.name,
        details.kind,
        details.is_spendable,
    )
    # What was held says nothing about what is owed, so those balances would only mislead.
    turned = account.kind is not None and (account.kind in OWED) != (details.kind in OWED)
    is_new_balance = account.balance_cents != details.balance_cents or turned or not renamed
    account.name = details.name
    account.kind = details.kind
    account.is_spendable = details.is_spendable
    if is_new_balance:
        account.balance_cents = details.balance_cents
        account.balance_updated_on = today
    try:
        await session.flush()
    except IntegrityError as exc:
        # The same name was saved by another request at the same moment.
        raise name_taken from exc
    if turned:
        await session.execute(
            delete(BalanceRecord).where(
                BalanceRecord.account_id == account.id, BalanceRecord.user_id == user_id
            )
        )
    if is_new_balance:
        await record_balance(session, account, details.balance_cents, today)
    # What a row means depends on the kind of account it is in.
    await resort(session, user_id)
