"""Asks about card payments and own-account moves that the person once sorted as something else.

Their answer for a shop beats anything the app works out, so it is never overwritten in silence.
"""

import uuid
from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from sqlalchemy import delete, update
from sqlalchemy.ext.asyncio import AsyncSession

from affordly.domain.accounts import OWED
from affordly.domain.bank_words import is_card_payment
from affordly.domain.categories import Category, CategorySource
from affordly.domain.sorting_types import Row
from affordly.domain.transfers import pair_moves
from affordly.models import MerchantRule, Transaction
from affordly.services.sorting import BATCH, load_rows, lock_sorting, resort


@dataclass(frozen=True)
class Doubt:
    row: Row
    category: str
    source: str


@dataclass(frozen=True)
class Review:
    doubts: list[Doubt]
    """Newest first."""
    total_cents: int


def find_doubts(rows: Mapping[str, tuple[Row, str, str]]) -> Review:
    # A row they set by hand and left where it is also answers for later rows from that shop.
    settled = {
        (row.merchant, category)
        for row, category, source in rows.values()
        if source == CategorySource.HAND
    }
    unsure = [
        Doubt(row, category, source)
        for row, category, source in rows.values()
        if source in (CategorySource.USER, CategorySource.TEXT)
        and category != Category.TRANSFERS
        and (row.merchant, category) not in settled
    ]
    partner = pair_moves(row for row, _, _ in rows.values()) if unsure else {}
    doubts = [
        doubt
        for doubt in unsure
        if doubt.row.id in partner
        or is_card_payment(
            doubt.row.description, doubt.row.amount_cents, on_card=doubt.row.kind in OWED
        )
    ]
    listed = {doubt.row.id for doubt in doubts}
    return Review(
        doubts=sorted(doubts, key=lambda d: (d.row.posted_on, d.row.id), reverse=True),
        total_cents=sum(
            abs(doubt.row.amount_cents)
            for doubt in doubts
            # Both halves of one payment are the same money, so it counts once.
            if doubt.row.amount_cents < 0 or partner.get(doubt.row.id) not in listed
        ),
    )


async def review(session: AsyncSession, user_id: uuid.UUID) -> Review:
    return find_doubts(await load_rows(session, user_id))


async def answer(session: AsyncSession, user_id: uuid.UUID, *, accept: bool) -> int:
    """Settle every row under review, and return how many there were."""
    await lock_sorting(session, user_id)
    rows = await load_rows(session, user_id)
    doubts = find_doubts(rows).doubts
    settled: dict[str, object] = {
        "category_source": CategorySource.HAND,
        # These rows no longer belong to an earlier change to many rows, so undo skips them.
        "change_id": None,
        "before_category": None,
        "before_source": None,
    }
    if accept:
        settled["category"] = Category.TRANSFERS
    ids = [uuid.UUID(doubt.row.id) for doubt in doubts]
    for start in range(0, len(ids), BATCH):
        await session.execute(
            update(Transaction)
            .where(Transaction.user_id == user_id, Transaction.id.in_(ids[start : start + BATCH]))
            .values(**settled)
            .execution_options(synchronize_session=False)
        )
    if accept:
        await _forget_answers(session, user_id, rows, doubts)
        await resort(session, user_id)
    return len(ids)


async def _forget_answers(
    session: AsyncSession,
    user_id: uuid.UUID,
    rows: Mapping[str, tuple[Row, str, str]],
    doubts: Sequence[Doubt],
) -> None:
    """Drop the answer for a shop that was only ever card payments, so later ones sort well."""
    in_use = Counter((row.merchant, category) for row, category, _ in rows.values())
    moved = Counter(
        (doubt.row.merchant, doubt.category)
        for doubt in doubts
        if doubt.source == CategorySource.USER
    )
    unused = [shop for (shop, category), count in moved.items() if in_use[shop, category] == count]
    for start in range(0, len(unused), BATCH):
        await session.execute(
            delete(MerchantRule).where(
                MerchantRule.user_id == user_id,
                MerchantRule.merchant_key.in_(unused[start : start + BATCH]),
            )
        )
