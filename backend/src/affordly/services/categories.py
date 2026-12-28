"""Categories a person makes for themselves."""

import secrets
import uuid

from sqlalchemy import delete, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from affordly.domain.categories import Category, CategorySource, OwnCategory
from affordly.errors import AppError, not_found
from affordly.models import (
    BudgetTarget,
    ChallengeRow,
    CustomCategory,
    MerchantRule,
    TextRuleRow,
    Transaction,
    TransactionPart,
)
from affordly.services.sorting import lock_sorting, resort

MAX_OWN_CATEGORIES = 40


async def list_own(session: AsyncSession, user_id: uuid.UUID) -> list[OwnCategory]:
    rows = await session.scalars(
        select(CustomCategory)
        .where(CustomCategory.user_id == user_id)
        .order_by(CustomCategory.name, CustomCategory.key)
    )
    return [OwnCategory(row.key, row.name, row.is_need) for row in rows]


async def check_category(session: AsyncSession, user_id: uuid.UUID, category: str) -> None:
    """Built-in categories are open to everyone. The rest belong to the person who made them."""
    if category in set(Category):
        return
    if category not in {own.key for own in await list_own(session, user_id)}:
        raise not_found("category")


async def save_category(
    session: AsyncSession, user_id: uuid.UUID, name: str, is_need: bool, key: str | None = None
) -> OwnCategory:
    """Add a category, or change the one with the given key."""
    existing = await list_own(session, user_id)
    if key is not None and all(own.key != key for own in existing):
        raise not_found("category")
    if key is None and len(existing) >= MAX_OWN_CATEGORIES:
        raise AppError(
            422, "too_many_categories", "You have reached the limit of 40 categories of your own."
        )
    name_taken = AppError(422, "name_taken", "You already have a category with that name.")
    if any(own.name.lower() == name.lower() and own.key != key for own in existing):
        raise name_taken
    saved = OwnCategory(key or f"own_{secrets.token_hex(8)}", name, is_need)
    try:
        if key is None:
            session.add(CustomCategory(key=saved.key, user_id=user_id, name=name, is_need=is_need))
            await session.flush()
        else:
            await session.execute(
                update(CustomCategory)
                .where(CustomCategory.key == key, CustomCategory.user_id == user_id)
                .values(name=name, is_need=is_need)
            )
    except IntegrityError as exc:
        # The same name was saved by another request at the same moment.
        raise name_taken from exc
    return saved


async def _take_from_parts(session: AsyncSession, user_id: uuid.UUID, key: str) -> None:
    """A category is going. Its parts wait for a new one, and the other parts stay as they are."""
    touched = await session.scalars(
        update(TransactionPart)
        .where(TransactionPart.user_id == user_id, TransactionPart.category == key)
        .values(category=Category.UNCATEGORIZED)
        .returning(TransactionPart.transaction_id)
        .execution_options(synchronize_session=False)
    )
    await session.execute(
        update(Transaction)
        .where(Transaction.id.in_(touched.all()), Transaction.category == key)
        .values(category=Category.UNCATEGORIZED, category_source=CategorySource.HAND)
        .execution_options(synchronize_session=False)
    )


async def remove_category(session: AsyncSession, user_id: uuid.UUID, key: str) -> None:
    """Its purchases go back to the category we would have guessed."""
    await lock_sorting(session, user_id)
    removed = await session.scalar(
        delete(CustomCategory)
        .where(CustomCategory.key == key, CustomCategory.user_id == user_id)
        .returning(CustomCategory.key)
    )
    if removed is None:
        raise not_found("category")
    for table in (MerchantRule, TextRuleRow, BudgetTarget, ChallengeRow):
        await session.execute(delete(table).where(table.user_id == user_id, table.category == key))
    await session.execute(
        update(Transaction)
        .where(Transaction.user_id == user_id, Transaction.before_category == key)
        .values(change_id=None, before_category=None, before_source=None)
    )
    await _take_from_parts(session, user_id, key)
    await session.execute(
        update(Transaction)
        .where(Transaction.user_id == user_id, Transaction.category == key)
        .values(category=Category.UNCATEGORIZED, category_source=CategorySource.NONE)
    )
    await resort(session, user_id)
