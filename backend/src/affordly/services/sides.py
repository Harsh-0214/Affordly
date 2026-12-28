"""What the person said about their purchases, and every list and total that follows from it."""

import uuid
from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, timedelta

from sqlalchemy import ColumnElement, and_, exists, func, not_, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from affordly.domain.categories import ESSENTIAL, NOT_SPENDING, Category
from affordly.domain.ledger import Rating
from affordly.domain.sides import Judge, Side
from affordly.domain.worth import Opinion
from affordly.models import CustomCategory, MerchantOpinion, Transaction
from affordly.services.categories import list_own

RATE_WINDOW = timedelta(days=60)
MOST_SHOPS_TO_RATE = 12
SURE_NEEDS = ESSENTIAL - {Category.UNCATEGORIZED}


async def load_opinions(session: AsyncSession, user_id: uuid.UUID) -> dict[str, Opinion]:
    rows = await session.execute(
        select(MerchantOpinion.merchant_key, MerchantOpinion.opinion).where(
            MerchantOpinion.user_id == user_id
        )
    )
    return {merchant: Opinion(opinion) for merchant, opinion in rows}


async def load_judge(session: AsyncSession, user_id: uuid.UUID) -> Judge:
    own = await list_own(session, user_id)
    needs = ESSENTIAL | {category.key for category in own if category.is_need}
    return Judge(await load_opinions(session, user_id), needs)


def _shop_is(opinion: Opinion) -> ColumnElement[bool]:
    return exists().where(
        MerchantOpinion.user_id == Transaction.user_id,
        MerchantOpinion.merchant_key == Transaction.merchant_key,
        MerchantOpinion.opinion == opinion,
    )


def on_side(side: Side) -> ColumnElement[bool]:
    """The same answer as `Judge`, for the database to filter by. Only money that was spent."""
    unrated = Transaction.verdict.is_(None)
    is_need = or_(
        Transaction.category.in_(SURE_NEEDS),
        exists().where(
            CustomCategory.user_id == Transaction.user_id,
            CustomCategory.key == Transaction.category,
            CustomCategory.is_need,
        ),
    )
    no_opinion = and_(unrated, not_(_shop_is(Opinion.KEEP)), not_(_shop_is(Opinion.CUT)))
    matches = {
        Side.GOOD: or_(Transaction.verdict == Rating.GOOD, and_(unrated, _shop_is(Opinion.KEEP))),
        Side.BAD: or_(Transaction.verdict == Rating.BAD, and_(unrated, _shop_is(Opinion.CUT))),
        Side.NEED: and_(no_opinion, is_need),
        Side.OPEN: and_(no_opinion, not_(is_need)),
    }[side]
    return and_(Transaction.category.not_in(NOT_SPENDING), Transaction.amount_cents < 0, matches)


@dataclass(frozen=True)
class VerdictChange:
    updated: int
    merchant: str | None
    """Set when all of them are from one shop."""
    others: int
    """How many more purchases there would follow an answer for the whole shop."""


async def set_verdict(
    session: AsyncSession,
    user_id: uuid.UUID,
    conditions: Sequence[ColumnElement[bool]],
    verdict: Rating | None,
) -> VerdictChange:
    """Only purchases have one. Pay and moves between accounts that were picked are left alone."""
    changed = await session.scalars(
        update(Transaction)
        .where(
            Transaction.user_id == user_id,
            Transaction.amount_cents < 0,
            Transaction.category.not_in(NOT_SPENDING),
            *conditions,
        )
        .values(verdict=verdict)
        .returning(Transaction.merchant_key)
        .execution_options(synchronize_session=False)
    )
    merchants = changed.all()
    shops = set(merchants)
    if len(shops) != 1 or verdict is None:
        return VerdictChange(len(merchants), None, 0)
    [merchant] = shops
    same = Opinion.KEEP if verdict is Rating.GOOD else Opinion.CUT
    others = await session.scalar(
        select(func.count())
        .select_from(Transaction)
        .where(
            Transaction.user_id == user_id,
            Transaction.merchant_key == merchant,
            Transaction.amount_cents < 0,
            Transaction.category.not_in(NOT_SPENDING),
            Transaction.verdict.is_(None),
            not_(_shop_is(same)),
        )
    )
    return VerdictChange(len(merchants), merchant, others or 0)


@dataclass(frozen=True)
class ToRate:
    merchant: str
    category: str
    cents: int
    purchases: list[Transaction]
    """Newest first."""


async def shops_to_rate(session: AsyncSession, user_id: uuid.UUID, newest: date) -> list[ToRate]:
    """What they wanted lately and have not rated, one row for each shop. Biggest first."""
    found = await session.scalars(
        select(Transaction)
        .where(
            Transaction.user_id == user_id,
            Transaction.posted_on > newest - RATE_WINDOW,
            on_side(Side.OPEN),
        )
        .order_by(Transaction.posted_on.desc(), Transaction.id)
    )
    shops: dict[str, list[Transaction]] = defaultdict(list)
    for item in found:
        shops[item.merchant_key].append(item)
    grouped = [
        ToRate(
            merchant=merchant,
            category=items[0].category,
            cents=-sum(item.amount_cents for item in items),
            purchases=items,
        )
        for merchant, items in shops.items()
    ]
    return sorted(grouped, key=lambda shop: (-shop.cents, shop.merchant))
