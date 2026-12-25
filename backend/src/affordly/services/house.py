import uuid
from collections.abc import Mapping
from dataclasses import fields

from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from affordly.domain.goals import Goal
from affordly.domain.house import HousePlan, cash_needed
from affordly.models import SavedHousePlan

PLAN_FIELDS = [field.name for field in fields(HousePlan)]


async def load_house_plan(session: AsyncSession, user_id: uuid.UUID) -> HousePlan | None:
    saved = await session.scalar(select(SavedHousePlan).where(SavedHousePlan.user_id == user_id))
    return HousePlan(**{name: getattr(saved, name) for name in PLAN_FIELDS}) if saved else None


async def save_house_plan(
    session: AsyncSession, user_id: uuid.UUID, values: Mapping[str, object]
) -> None:
    await session.execute(
        insert(SavedHousePlan)
        .values(user_id=user_id, **values)
        .on_conflict_do_update(index_elements=["user_id"], set_=dict(values))
    )


async def remove_house_plan(session: AsyncSession, user_id: uuid.UUID) -> None:
    await session.execute(delete(SavedHousePlan).where(SavedHousePlan.user_id == user_id))


def as_goal(plan: HousePlan) -> Goal:
    """Saving for a house uses the same monthly money as any other goal."""
    return Goal("house", "House", cash_needed(plan), plan.saved_cents, plan.monthly_cents, None)
