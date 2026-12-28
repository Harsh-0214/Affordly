import uuid
from datetime import date

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from affordly.domain.wishes import Decision, ready_on
from affordly.errors import AppError, not_found
from affordly.models import Wish

MOST_WAITING = 50


async def list_waiting(session: AsyncSession, user_id: uuid.UUID) -> list[Wish]:
    """Not decided yet, the ones to decide on first."""
    rows = await session.scalars(
        select(Wish)
        .where(Wish.user_id == user_id, Wish.decision.is_(None))
        .order_by(Wish.ready_on, Wish.name, Wish.id)
    )
    return list(rows)


async def total_skipped(session: AsyncSession, user_id: uuid.UUID) -> tuple[int, int]:
    """How many things were left in the shop, and what they would have cost."""
    count, cents = (
        await session.execute(
            select(func.count(), func.coalesce(func.sum(Wish.price_cents), 0)).where(
                Wish.user_id == user_id, Wish.decision == Decision.SKIPPED
            )
        )
    ).one()
    return count, int(cents)


async def add_wish(
    session: AsyncSession, user_id: uuid.UUID, name: str, price_cents: int, today: date
) -> None:
    if len(await list_waiting(session, user_id)) >= MOST_WAITING:
        raise AppError(422, "too_many_wishes", "That is a long list. Decide on a few first.")
    session.add(
        Wish(
            user_id=user_id,
            name=name,
            price_cents=price_cents,
            added_on=today,
            ready_on=ready_on(price_cents, today),
        )
    )


async def decide(
    session: AsyncSession,
    user_id: uuid.UUID,
    wish_id: uuid.UUID,
    decision: Decision | None,
    today: date,
) -> None:
    """None takes the answer back."""
    wish = await session.scalar(select(Wish).where(Wish.id == wish_id, Wish.user_id == user_id))
    if wish is None:
        raise not_found("wish")
    wish.decision = decision
    wish.decided_on = today if decision else None


async def forget_wish(session: AsyncSession, user_id: uuid.UUID, wish_id: uuid.UUID) -> None:
    gone = await session.scalar(
        delete(Wish).where(Wish.id == wish_id, Wish.user_id == user_id).returning(Wish.id)
    )
    if gone is None:
        raise not_found("wish")
