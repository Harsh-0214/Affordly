import uuid
from dataclasses import dataclass
from datetime import date

from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from affordly.domain.budget import Budget, build_budget
from affordly.domain.periods import Month
from affordly.domain.spending import spent_by_category
from affordly.models import BudgetTarget
from affordly.services.snapshot import load_snapshot


@dataclass(frozen=True)
class MonthlyBudget:
    budget: Budget
    month: Month
    through_day: int
    typical_months_used: int


async def chosen_limits(session: AsyncSession, user_id: uuid.UUID) -> dict[str, int]:
    """The monthly amounts someone set themselves, rather than the ones we suggest."""
    targets = await session.scalars(select(BudgetTarget).where(BudgetTarget.user_id == user_id))
    return {target.category: target.target_cents for target in targets}


async def load_budget(
    session: AsyncSession, user_id: uuid.UUID, today: date
) -> MonthlyBudget | None:
    """None means there is no spending to build a budget from yet."""
    money = await load_snapshot(session, user_id, today)
    if money.data_through is None:
        return None
    month = Month.of(money.data_through)
    budget = build_budget(
        typical=money.typical.by_category,
        spent=spent_by_category(money.entries, month.first, month.last),
        custom=await chosen_limits(session, user_id),
        income_cents=money.income_cents,
        saving_cents=money.goal_saving_cents,
        scheduled_cents=money.payment_plan.monthly_cents,
        needs=money.needs,
    )
    return MonthlyBudget(budget, month, money.data_through.day, money.typical.months)


async def set_target(
    session: AsyncSession, user_id: uuid.UUID, category: str, target_cents: int
) -> None:
    await session.execute(
        insert(BudgetTarget)
        .values(user_id=user_id, category=category, target_cents=target_cents)
        .on_conflict_do_update(
            index_elements=["user_id", "category"], set_={"target_cents": target_cents}
        )
    )


async def reset_target(session: AsyncSession, user_id: uuid.UUID, category: str) -> None:
    await session.execute(
        delete(BudgetTarget).where(
            BudgetTarget.user_id == user_id, BudgetTarget.category == category
        )
    )
