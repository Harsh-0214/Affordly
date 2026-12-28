"""Purchases in several parts, and what friends still owe for theirs."""

import uuid
from collections import defaultdict
from collections.abc import Collection, Sequence
from dataclasses import dataclass
from datetime import date

from sqlalchemy import ColumnElement, delete, exists, select
from sqlalchemy.ext.asyncio import AsyncSession

from affordly.domain.categories import Category, CategorySource
from affordly.domain.splits import (
    FROM_A_FRIEND,
    Deposit,
    Owed,
    Part,
    SplitError,
    check_split,
    main_category,
    match_deposits,
)
from affordly.errors import AppError, not_found
from affordly.models import Transaction, TransactionPart
from affordly.services.categories import check_category
from affordly.services.sorting import lock_sorting, resort


def is_split() -> ColumnElement[bool]:
    return exists().where(TransactionPart.transaction_id == Transaction.id)


async def parts_of(
    session: AsyncSession, ids: Collection[uuid.UUID]
) -> dict[uuid.UUID, list[TransactionPart]]:
    parts: dict[uuid.UUID, list[TransactionPart]] = defaultdict(list)
    if not ids:
        return parts
    for part in await session.scalars(
        select(TransactionPart)
        .where(TransactionPart.transaction_id.in_(ids))
        .order_by(TransactionPart.place)
    ):
        parts[part.transaction_id].append(part)
    return parts


async def _own_purchase(
    session: AsyncSession, user_id: uuid.UUID, transaction_id: uuid.UUID
) -> Transaction:
    item = await session.scalar(
        select(Transaction).where(Transaction.id == transaction_id, Transaction.user_id == user_id)
    )
    if item is None:
        raise not_found("transaction")
    return item


async def split(
    session: AsyncSession, user_id: uuid.UUID, transaction_id: uuid.UUID, parts: Sequence[Part]
) -> Transaction:
    """Put a purchase in parts, in place of any it had."""
    await lock_sorting(session, user_id)
    item = await _own_purchase(session, user_id, transaction_id)
    try:
        check_split(item.amount_cents, parts)
    except SplitError as exc:
        raise AppError(422, "bad_split", str(exc)) from exc
    for part in parts:
        await check_category(session, user_id, part.category)
    # Changing another part must not make a friend owe twice.
    paid_back = {
        (part.owed_by, part.amount_cents): part.paid_back_on
        for part in (await parts_of(session, [item.id]))[item.id]
        if part.paid_back_on
    }
    await session.execute(delete(TransactionPart).where(TransactionPart.transaction_id == item.id))
    session.add_all(
        TransactionPart(
            user_id=user_id,
            transaction_id=item.id,
            place=place,
            amount_cents=-part.amount_cents,
            category=part.category,
            owed_by=part.owed_by,
            paid_back_on=paid_back.pop((part.owed_by, -part.amount_cents), None),
        )
        for place, part in enumerate(parts)
    )
    # By hand, so nothing automatic sorts the purchase again while it is split.
    item.category, item.category_source = main_category(parts), CategorySource.HAND
    item.change_id = item.before_category = item.before_source = None
    await resort(session, user_id)
    await session.refresh(item)
    return item


async def put_together(
    session: AsyncSession, user_id: uuid.UUID, transaction_id: uuid.UUID
) -> Transaction:
    """Back to one purchase, in the category we would have picked."""
    await lock_sorting(session, user_id)
    item = await _own_purchase(session, user_id, transaction_id)
    removed = await session.scalars(
        delete(TransactionPart)
        .where(TransactionPart.transaction_id == item.id)
        .returning(TransactionPart.id)
    )
    if not removed.all():
        raise not_found("split")
    item.category, item.category_source = Category.UNCATEGORIZED, CategorySource.NONE
    await resort(session, user_id)
    await session.refresh(item)
    return item


@dataclass(frozen=True)
class OwedPart:
    part: TransactionPart
    bought: Transaction
    deposit: Deposit | None
    """Money that came in and looks like it."""


async def still_owed(session: AsyncSession, user_id: uuid.UUID) -> list[OwedPart]:
    """What friends have yet to pay back, oldest first."""
    found = await session.execute(
        select(TransactionPart, Transaction)
        .join(Transaction, Transaction.id == TransactionPart.transaction_id)
        .where(
            TransactionPart.user_id == user_id,
            TransactionPart.owed_by.is_not(None),
            TransactionPart.paid_back_on.is_(None),
        )
        .order_by(Transaction.posted_on, Transaction.id, TransactionPart.place)
    )
    rows = [(part, bought) for part, bought in found]
    if not rows:
        return []
    deposits = await session.scalars(
        select(Transaction).where(
            Transaction.user_id == user_id,
            Transaction.amount_cents.in_({-part.amount_cents for part, _ in rows}),
            Transaction.category.in_(FROM_A_FRIEND),
        )
    )
    matches = match_deposits(
        [
            Owed(
                str(part.id),
                part.owed_by or "",
                -part.amount_cents,
                bought.posted_on,
                bought.merchant_key,
            )
            for part, bought in rows
        ],
        [
            Deposit(
                str(item.id),
                item.posted_on,
                item.description,
                item.merchant_key,
                item.amount_cents,
            )
            for item in deposits
        ],
    )
    return [OwedPart(part, bought, matches.get(str(part.id))) for part, bought in rows]


async def set_paid_back(
    session: AsyncSession,
    user_id: uuid.UUID,
    part_id: uuid.UUID,
    paid_back_on: date | None,
    deposit_id: uuid.UUID | None = None,
) -> None:
    """A deposit that settles a debt is the person's own money coming back, so not income."""
    await lock_sorting(session, user_id)
    part = await session.scalar(
        select(TransactionPart).where(
            TransactionPart.id == part_id,
            TransactionPart.user_id == user_id,
            TransactionPart.owed_by.is_not(None),
        )
    )
    if part is None:
        raise not_found("part")
    part.paid_back_on = paid_back_on
    if deposit_id is None:
        return
    deposit = await _own_purchase(session, user_id, deposit_id)
    if deposit.amount_cents != -part.amount_cents:
        raise AppError(422, "wrong_amount", "That is not the amount they owe you.")
    part.paid_back_on = deposit.posted_on
    deposit.category, deposit.category_source = Category.TRANSFERS, CategorySource.HAND
    deposit.change_id = deposit.before_category = deposit.before_source = None
    await resort(session, user_id)
