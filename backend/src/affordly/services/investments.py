"""What an investment account holds. The holdings also set the balance of the account."""

import uuid
from collections.abc import Sequence
from dataclasses import dataclass, replace
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from affordly.domain.accounts import INVESTABLE, AccountKind
from affordly.errors import AppError
from affordly.models import Account, Holding
from affordly.services.accounts import record_balance
from affordly.services.ledger import find_or_create_account, list_accounts


@dataclass(frozen=True)
class HoldingDetails:
    symbol: str
    name: str
    quantity: Decimal | None
    value_cents: int
    cost_cents: int | None


async def list_holdings(
    session: AsyncSession, user_id: uuid.UUID
) -> list[tuple[Account, list[Holding]]]:
    """Accounts that can hold investments, each with its holdings, biggest first."""
    held = await session.scalars(
        select(Holding)
        .where(Holding.user_id == user_id)
        .order_by(Holding.value_cents.desc(), Holding.symbol)
    )
    holdings = held.all()
    return [
        (account, [holding for holding in holdings if holding.account_id == account.id])
        for account in await list_accounts(session, user_id)
        if account.kind in INVESTABLE
    ]


def _is_same_price(item: HoldingDetails, before: Holding) -> bool:
    if not (before.listing and before.quantity and item.quantity):
        return False
    return abs(
        Decimal(before.value_cents) / before.quantity - Decimal(item.value_cents) / item.quantity
    ) < Decimal(1)


def _at_known_price(item: HoldingDetails, before: Holding | None) -> HoldingDetails:
    """Someone who bought more only has to change the number of shares, once we know the price."""
    if before is None or not (before.listing and before.quantity and item.quantity):
        return item
    if item.quantity == before.quantity or item.value_cents != before.value_cents:
        return item
    worth = Decimal(before.value_cents) / before.quantity * item.quantity
    return replace(item, value_cents=int(worth.quantize(Decimal(1), ROUND_HALF_UP)))


def _priced_on(item: HoldingDetails, before: Holding | None, today: date) -> date:
    """Someone who only fixed a name did not tell us what it is worth today."""
    if before and before.priced_on and _is_same_price(item, before):
        return before.priced_on
    return today


async def save_holdings(
    session: AsyncSession,
    user_id: uuid.UUID,
    name: str,
    kind: AccountKind,
    details: Sequence[HoldingDetails],
    today: date,
) -> None:
    """The list replaces what the account held before."""
    account = await find_or_create_account(session, user_id, name, kind)
    if account.kind not in INVESTABLE:
        raise AppError(
            422, "not_investments", "That account cannot hold investments. Pick another name."
        )
    before = {
        holding.symbol: holding
        for holding in await session.scalars(
            select(Holding).where(Holding.account_id == account.id, Holding.user_id == user_id)
        )
    }
    details = [_at_known_price(item, before.get(item.symbol)) for item in details]
    await session.execute(
        delete(Holding).where(Holding.account_id == account.id, Holding.user_id == user_id)
    )
    session.add_all(
        Holding(
            user_id=user_id,
            account_id=account.id,
            symbol=item.symbol,
            name=item.name,
            quantity=item.quantity,
            value_cents=item.value_cents,
            cost_cents=item.cost_cents,
            priced_on=_priced_on(item, before.get(item.symbol), today),
        )
        for item in details
    )
    account.balance_cents = sum(item.value_cents for item in details)
    account.balance_updated_on = today
    await record_balance(session, account, account.balance_cents, today)
