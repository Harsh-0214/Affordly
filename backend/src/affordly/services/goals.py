import uuid
from collections.abc import Mapping

from sqlalchemy import delete, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from affordly.domain.goals import Goal
from affordly.domain.money import MAX_CENTS
from affordly.errors import AppError, not_found
from affordly.models import SavingsGoal

MAX_GOALS_PER_USER = 50


async def load_goals(session: AsyncSession, user_id: uuid.UUID) -> list[Goal]:
    rows = await session.scalars(
        select(SavingsGoal)
        .where(SavingsGoal.user_id == user_id)
        .order_by(SavingsGoal.created_at, SavingsGoal.name)
    )
    return [
        Goal(str(g.id), g.name, g.target_cents, g.saved_cents, g.monthly_cents, g.deadline)
        for g in rows
    ]


async def add_goal(session: AsyncSession, user_id: uuid.UUID, values: Mapping[str, object]) -> None:
    existing = await session.scalar(
        select(func.count()).select_from(SavingsGoal).where(SavingsGoal.user_id == user_id)
    )
    if (existing or 0) >= MAX_GOALS_PER_USER:
        raise AppError(422, "too_many_goals", "You have reached the limit of 50 goals.")
    session.add(SavingsGoal(user_id=user_id, **values))


async def change_goal(
    session: AsyncSession, user_id: uuid.UUID, goal_id: uuid.UUID, values: Mapping[str, object]
) -> None:
    changed = await session.scalar(
        update(SavingsGoal)
        .where(SavingsGoal.id == goal_id, SavingsGoal.user_id == user_id)
        .values(**values)
        .returning(SavingsGoal.id)
    )
    if changed is None:
        raise not_found("goal")


async def add_deposit(
    session: AsyncSession, user_id: uuid.UUID, goal_id: uuid.UUID, amount_cents: int
) -> None:
    """Add in the database, so two deposits at the same moment both count."""
    await change_goal(
        session,
        user_id,
        goal_id,
        {"saved_cents": func.least(SavingsGoal.saved_cents + amount_cents, MAX_CENTS)},
    )


async def remove_goal(session: AsyncSession, user_id: uuid.UUID, goal_id: uuid.UUID) -> None:
    removed = await session.scalar(
        delete(SavingsGoal)
        .where(SavingsGoal.id == goal_id, SavingsGoal.user_id == user_id)
        .returning(SavingsGoal.id)
    )
    if removed is None:
        raise not_found("goal")
