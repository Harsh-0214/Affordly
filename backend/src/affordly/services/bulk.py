"""Puts many transactions in one category at once, and takes that back again."""

import uuid
from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass, field

from sqlalchemy import ColumnElement, delete, func, or_, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from affordly.domain.categories import Category, CategorySource, is_about_deposits
from affordly.errors import AppError, not_found
from affordly.models import MerchantRule, TextRuleRow, Transaction
from affordly.services.categories import check_category
from affordly.services.ledger import TransactionFilter, matching
from affordly.services.sorting import BATCH, lock_sorting, resort
from affordly.services.splits import is_split

MAX_IDS = 1_000
UNSORTED = Category.UNCATEGORIZED


@dataclass(frozen=True)
class Everything:
    """All that fits a filter, apart from a few."""

    wanted: TransactionFilter
    expected: int
    """How many the person saw. If that is no longer right, they should look again first."""
    except_ids: Sequence[uuid.UUID] = field(default=())


@dataclass(frozen=True)
class BulkChange:
    updated: int
    by_hand: int
    """How many of them the person had already put somewhere else themselves."""
    change_id: uuid.UUID
    still_split: int = 0
    """How many were left alone, since each of their parts has a category of its own."""


async def check_own_rows(
    session: AsyncSession, user_id: uuid.UUID, ids: Collection[uuid.UUID]
) -> None:
    if not ids:
        return
    found = await session.scalar(
        select(func.count())
        .select_from(Transaction)
        .where(Transaction.user_id == user_id, Transaction.id.in_(ids))
    )
    if found != len(set(ids)):
        raise not_found("transaction")


async def picked_rows(
    session: AsyncSession, user_id: uuid.UUID, picked: Sequence[uuid.UUID] | Everything
) -> list[ColumnElement[bool]]:
    """The conditions for what the person ticked, once we are sure it is what they saw."""
    if not isinstance(picked, Everything):
        await check_own_rows(session, user_id, picked)
        return [Transaction.user_id == user_id, Transaction.id.in_(picked)]
    conditions = matching(user_id, picked.wanted)
    count = await session.scalar(select(func.count()).select_from(Transaction).where(*conditions))
    if count != picked.expected:
        raise AppError(409, "list_changed", "Your list just changed. Have another look.")
    await check_own_rows(session, user_id, picked.except_ids)
    if picked.except_ids:
        conditions.append(Transaction.id.not_in(picked.except_ids))
    return conditions


async def assign(
    session: AsyncSession,
    user_id: uuid.UUID,
    category: str,
    picked: Sequence[uuid.UUID] | Everything,
    *,
    remember_shops: bool = False,
) -> BulkChange:
    """Set these rows by hand. With `remember_shops`, the rest of each shop follows too."""
    await lock_sorting(session, user_id)
    await check_category(session, user_id, category)
    change_id = uuid.uuid4()
    conditions = await picked_rows(session, user_id, picked)
    still_split = await session.scalar(
        select(func.count()).select_from(Transaction).where(*conditions, is_split())
    )
    updated, by_hand = await _answer(
        session, user_id, category, change_id, conditions, remember_shops=remember_shops
    )
    changed = await resort(session, user_id)
    return BulkChange(
        updated + (changed if remember_shops else 0), by_hand, change_id, still_split or 0
    )


async def answer_shops(
    session: AsyncSession, user_id: uuid.UUID, answers: Mapping[str, Sequence[uuid.UUID]]
) -> BulkChange:
    """Several answers at once, each for whole shops. One undo takes back all of them."""
    await lock_sorting(session, user_id)
    change_id = uuid.uuid4()
    updated = by_hand = 0
    for category, ids in answers.items():
        await check_category(session, user_id, category)
        await check_own_rows(session, user_id, ids)
        more, moved = await _answer(
            session,
            user_id,
            category,
            change_id,
            [Transaction.user_id == user_id, Transaction.id.in_(ids)],
            remember_shops=True,
        )
        updated, by_hand = updated + more, by_hand + moved
    return BulkChange(updated + await resort(session, user_id), by_hand, change_id)


async def _answer(
    session: AsyncSession,
    user_id: uuid.UUID,
    category: str,
    change_id: uuid.UUID,
    conditions: Sequence[ColumnElement[bool]],
    *,
    remember_shops: bool,
) -> tuple[int, int]:
    """How many rows it set, and how many of those the person had put somewhere else."""
    rows = await _set_by_hand(session, category, change_id, conditions)
    updated = len(rows)
    if remember_shops:
        answers = {(row.shop, is_about_deposits(category, row.amount_cents)) for row in rows}
        for is_money_in in (False, True):
            shops = sorted(shop for shop, deposits in answers if deposits is is_money_in)
            updated += await _remember(
                session, user_id, category, change_id, shops, is_money_in=is_money_in
            )
    by_hand = sum(row.was_by_hand and row.before not in (category, UNSORTED) for row in rows)
    return updated, by_hand


@dataclass(frozen=True)
class _Changed:
    shop: str
    amount_cents: int
    before: str
    was_by_hand: bool


async def _set_by_hand(
    session: AsyncSession,
    category: str,
    change_id: uuid.UUID,
    conditions: Sequence[ColumnElement[bool]],
) -> list[_Changed]:
    changed = await session.execute(
        update(Transaction)
        .where(*conditions, ~is_split())
        .values(
            before_category=Transaction.category,
            before_source=Transaction.category_source,
            change_id=change_id,
            category=category,
            category_source=CategorySource.HAND,
        )
        .returning(
            Transaction.merchant_key,
            Transaction.amount_cents,
            Transaction.before_category,
            Transaction.before_source,
        )
        .execution_options(synchronize_session=False)
    )
    return [
        _Changed(shop, cents, before or "", source == CategorySource.HAND)
        for shop, cents, before, source in changed
    ]


async def _remember(
    session: AsyncSession,
    user_id: uuid.UUID,
    category: str,
    change_id: uuid.UUID,
    shops: Sequence[str],
    *,
    is_money_in: bool,
) -> int:
    """Save the answer for every shop without one. Returns how many more rows were set by hand."""
    covered = [Transaction.amount_cents > 0] if is_money_in else []
    more = 0
    for start in range(0, len(shops), BATCH):
        batch = shops[start : start + BATCH]
        answer = insert(MerchantRule).values(
            [
                {
                    "user_id": user_id,
                    "merchant_key": shop,
                    "is_money_in": is_money_in,
                    "category": category,
                    "source": CategorySource.USER,
                    "change_id": change_id,
                }
                for shop in batch
            ]
        )
        await session.execute(
            answer.on_conflict_do_update(
                index_elements=["user_id", "merchant_key", "is_money_in"],
                set_={
                    "category": category,
                    "source": CategorySource.USER,
                    "change_id": change_id,
                },
                # A guess by the AI, or "not sorted yet", is not an answer.
                where=or_(
                    MerchantRule.source == CategorySource.AI,
                    MerchantRule.category == Category.UNCATEGORIZED,
                ),
            )
        )
        # Rows that were left alone while still unsorted belong to the shop as well.
        more += len(
            await _set_by_hand(
                session,
                category,
                change_id,
                [
                    Transaction.user_id == user_id,
                    Transaction.merchant_key.in_(batch),
                    Transaction.category == Category.UNCATEGORIZED,
                    Transaction.category_source == CategorySource.HAND,
                    Transaction.change_id.is_distinct_from(change_id),
                    *covered,
                ],
            )
        )
    return more


async def undo(session: AsyncSession, user_id: uuid.UUID, change_id: uuid.UUID) -> int:
    """Take back one change, and return how many rows it put back.

    A rule's own ID is the ID of its change, so this also takes back a rule and the rows that were
    left out of it. A row that was changed again since then stays as it is.
    """
    await lock_sorting(session, user_id)
    rows = await session.scalars(
        update(Transaction)
        .where(
            Transaction.user_id == user_id,
            Transaction.change_id == change_id,
            Transaction.category_source == CategorySource.HAND,
            Transaction.before_category.is_not(None),
        )
        .values(
            category=Transaction.before_category,
            category_source=Transaction.before_source,
            change_id=None,
            before_category=None,
            before_source=None,
        )
        .returning(Transaction.id)
        .execution_options(synchronize_session=False)
    )
    put_back = len(rows.all())
    shops = await session.scalars(
        delete(MerchantRule)
        .where(MerchantRule.user_id == user_id, MerchantRule.change_id == change_id)
        .returning(MerchantRule.merchant_key)
        .execution_options(synchronize_session=False)
    )
    rules = await session.scalars(
        delete(TextRuleRow)
        .where(TextRuleRow.user_id == user_id, TextRuleRow.id == change_id)
        .returning(TextRuleRow.id)
        .execution_options(synchronize_session=False)
    )
    if not (put_back + len(shops.all()) + len(rules.all())):
        raise not_found("change")
    return put_back + await resort(session, user_id)
