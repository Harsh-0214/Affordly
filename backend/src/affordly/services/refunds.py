"""What the person returned, and whether the money is back yet."""

import uuid
from collections.abc import Collection
from dataclasses import dataclass
from datetime import date

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from affordly.domain.categories import NOT_SPENDING, Category, CategorySource
from affordly.domain.refunds import MoneyBack, Returned, is_late, match_refunds
from affordly.errors import AppError, not_found
from affordly.models import AwaitedRefund, Transaction
from affordly.services.sorting import lock_sorting, resort


async def _own(session: AsyncSession, user_id: uuid.UUID, item_id: uuid.UUID) -> Transaction:
    item = await session.scalar(
        select(Transaction).where(Transaction.id == item_id, Transaction.user_id == user_id)
    )
    if item is None:
        raise not_found("transaction")
    return item


async def refunds_of(
    session: AsyncSession, ids: Collection[uuid.UUID]
) -> dict[uuid.UUID, AwaitedRefund]:
    if not ids:
        return {}
    rows = await session.scalars(select(AwaitedRefund).where(AwaitedRefund.transaction_id.in_(ids)))
    return {row.transaction_id: row for row in rows}


async def expect_refund(
    session: AsyncSession, user_id: uuid.UUID, item_id: uuid.UUID, cents: int, today: date
) -> None:
    """They returned something. Doing it again changes the amount."""
    await lock_sorting(session, user_id)
    item = await _own(session, user_id, item_id)
    if item.amount_cents >= 0 or item.category in NOT_SPENDING:
        raise AppError(422, "not_a_purchase", "Only something you bought can be returned.")
    if cents > -item.amount_cents:
        raise AppError(422, "too_much", "You cannot get back more than you paid.")
    row = await session.get(AwaitedRefund, item.id)
    if row is None:
        session.add(
            AwaitedRefund(
                transaction_id=item.id, user_id=user_id, amount_cents=cents, asked_on=today
            )
        )
    else:
        row.amount_cents, row.refunded_on = cents, None


async def forget_refund(session: AsyncSession, user_id: uuid.UUID, item_id: uuid.UUID) -> None:
    removed = await session.scalar(
        delete(AwaitedRefund)
        .where(AwaitedRefund.transaction_id == item_id, AwaitedRefund.user_id == user_id)
        .returning(AwaitedRefund.transaction_id)
    )
    if removed is None:
        raise not_found("refund")


@dataclass(frozen=True)
class Waiting:
    refund: AwaitedRefund
    bought: Transaction
    deposit: MoneyBack | None
    """Money that came in and looks like it."""
    days: int
    is_late: bool


async def waiting_for(session: AsyncSession, user_id: uuid.UUID, today: date) -> list[Waiting]:
    """Refunds that are still on their way, oldest first."""
    found = await session.execute(
        select(AwaitedRefund, Transaction)
        .join(Transaction, Transaction.id == AwaitedRefund.transaction_id)
        .where(AwaitedRefund.user_id == user_id, AwaitedRefund.refunded_on.is_(None))
        .order_by(AwaitedRefund.asked_on, Transaction.posted_on, Transaction.id)
    )
    rows = [(refund, bought) for refund, bought in found]
    if not rows:
        return []
    deposits = await session.scalars(
        select(Transaction).where(
            Transaction.user_id == user_id,
            Transaction.amount_cents.in_({refund.amount_cents for refund, _ in rows}),
            Transaction.category != Category.PAY,
        )
    )
    matches = match_refunds(
        [
            Returned(str(bought.id), bought.merchant_key, refund.amount_cents, bought.posted_on)
            for refund, bought in rows
        ],
        [
            MoneyBack(
                str(item.id),
                item.posted_on,
                item.description,
                item.merchant_key,
                item.amount_cents,
            )
            for item in deposits
        ],
    )
    return [
        Waiting(
            refund,
            bought,
            matches.get(str(bought.id)),
            max((today - refund.asked_on).days, 0),
            is_late(refund.asked_on, today),
        )
        for refund, bought in rows
    ]


async def settle_refund(
    session: AsyncSession,
    user_id: uuid.UUID,
    item_id: uuid.UUID,
    today: date,
    deposit_id: uuid.UUID | None,
) -> None:
    """The money is back. The deposit then takes the purchase off its category, and is no income."""
    await lock_sorting(session, user_id)
    refund = await session.scalar(
        select(AwaitedRefund).where(
            AwaitedRefund.transaction_id == item_id, AwaitedRefund.user_id == user_id
        )
    )
    if refund is None:
        raise not_found("refund")
    refund.refunded_on = today
    if deposit_id is None:
        return
    bought = await _own(session, user_id, item_id)
    deposit = await _own(session, user_id, deposit_id)
    if deposit.amount_cents != refund.amount_cents:
        raise AppError(422, "wrong_amount", "That is not the amount you are waiting for.")
    refund.refunded_on = deposit.posted_on
    deposit.category, deposit.category_source = bought.category, CategorySource.HAND
    deposit.verdict = bought.verdict
    deposit.change_id = deposit.before_category = deposit.before_source = None
    await resort(session, user_id)
