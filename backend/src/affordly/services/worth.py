import uuid
from datetime import date

from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from affordly.domain.recurring import find_recurring
from affordly.domain.worth import Decision, Opinion, Review, review_spending, shops
from affordly.errors import not_found
from affordly.models import MerchantOpinion
from affordly.services.ledger import load_entries
from affordly.services.snapshot import Snapshot


async def load_decisions(session: AsyncSession, user_id: uuid.UUID) -> list[Decision]:
    rows = await session.scalars(
        select(MerchantOpinion)
        .where(MerchantOpinion.user_id == user_id)
        .order_by(MerchantOpinion.before_cents.desc(), MerchantOpinion.merchant_key)
    )
    return [
        Decision(row.merchant_key, Opinion(row.opinion), row.decided_on, row.before_cents)
        for row in rows
    ]


async def load_review(session: AsyncSession, user_id: uuid.UUID, money: Snapshot) -> Review:
    return review_spending(
        entries=money.entries,
        recurring=money.recurring,
        typical=money.typical.by_category,
        needs=money.needs,
        goals=money.all_goals,
        decisions=await load_decisions(session, user_id),
    )


async def set_opinion(
    session: AsyncSession, user_id: uuid.UUID, merchant: str, opinion: Opinion | None, today: date
) -> None:
    """Remember what the person thinks of a shop. None forgets it."""
    if opinion is None:
        await session.execute(
            delete(MerchantOpinion).where(
                MerchantOpinion.user_id == user_id, MerchantOpinion.merchant_key == merchant
            )
        )
        return
    entries = await load_entries(session, user_id)
    newest = max((entry.posted_on for entry in entries), default=today)
    shop = shops(entries, find_recurring(entries, newest)).get(merchant)
    if shop is None and not any(e.merchant == merchant and e.is_spending for e in entries):
        raise not_found("shop")
    # A shop from long ago can still be judged. It just costs nothing a month any more.
    before = shop.monthly_cents if shop else 0
    values = {"opinion": opinion, "decided_on": today, "before_cents": before}
    await session.execute(
        insert(MerchantOpinion)
        .values(user_id=user_id, merchant_key=merchant, **values)
        .on_conflict_do_update(index_elements=["user_id", "merchant_key"], set_=values)
    )
