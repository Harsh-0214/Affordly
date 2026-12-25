import uuid
from dataclasses import dataclass

from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from runway.domain.budget import Budget, build_budget
from runway.domain.categories import Category
from runway.domain.periods import Month
from runway.domain.spending import spent_by_category, typical_month
from runway.models import BudgetTarget
from runway.services.ledger import load_entries
from runway.services.profile import load_profile, monthly_income


@dataclass(frozen=True)
class MonthlyBudget:
    budget: Budget
    month: Month
    through_day: int
    typical_months_used: int


async def load_budget(session: AsyncSession, user_id: uuid.UUID) -> MonthlyBudget | None:
    """None means there is no spending to build a budget from yet."""
    entries = await load_entries(session, user_id)
    if not entries:
        return None
    data_through = max(entry.posted_on for entry in entries)
    month = Month.of(data_through)
    typical = typical_month(entries)
    targets = await session.scalars(select(BudgetTarget).where(BudgetTarget.user_id == user_id))
    budget = build_budget(
        typical=typical.by_category,
        spent=spent_by_category(entries, month.first, month.last),
        custom={Category(target.category): target.target_cents for target in targets},
        income_cents=monthly_income(await load_profile(session, user_id)),
        saving_cents=0,
    )
    return MonthlyBudget(budget, month, data_through.day, typical.months)


async def set_target(
    session: AsyncSession, user_id: uuid.UUID, category: Category, target_cents: int
) -> None:
    await session.execute(
        insert(BudgetTarget)
        .values(user_id=user_id, category=category, target_cents=target_cents)
        .on_conflict_do_update(
            index_elements=["user_id", "category"], set_={"target_cents": target_cents}
        )
    )


async def reset_target(session: AsyncSession, user_id: uuid.UUID, category: Category) -> None:
    await session.execute(
        delete(BudgetTarget).where(
            BudgetTarget.user_id == user_id, BudgetTarget.category == category
        )
    )
