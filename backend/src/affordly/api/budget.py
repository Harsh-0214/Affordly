from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict

from affordly.api.fields import AnyCategory, Cents
from affordly.auth import CurrentUser, Session
from affordly.domain.categories import NOT_SPENDING
from affordly.errors import AppError
from affordly.services.budget import load_budget, reset_target, set_target
from affordly.services.categories import check_category
from affordly.services.snapshot import today_for

router = APIRouter(prefix="/budget", tags=["budget"])


class BudgetLineRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    category: AnyCategory
    typical_cents: int
    suggested_cents: int
    target_cents: int
    is_custom: bool
    spent_cents: int
    left_cents: int


class BudgetRead(BaseModel):
    month: str
    through_day: int
    typical_months_used: int
    income_cents: int | None
    saving_cents: int
    scheduled_cents: int
    is_trimmed: bool
    total_target_cents: int
    total_spent_cents: int
    left_over_cents: int | None
    lines: list[BudgetLineRead]


class BudgetResponse(BaseModel):
    budget: BudgetRead | None


class TargetUpdate(BaseModel):
    target_cents: Cents


@router.get("")
async def read_budget(user: CurrentUser, session: Session) -> BudgetResponse:
    monthly = await load_budget(session, user.id, today_for(user))
    if monthly is None:
        return BudgetResponse(budget=None)
    budget = monthly.budget
    return BudgetResponse(
        budget=BudgetRead(
            month=str(monthly.month),
            through_day=monthly.through_day,
            typical_months_used=monthly.typical_months_used,
            income_cents=budget.income_cents,
            saving_cents=budget.saving_cents,
            scheduled_cents=budget.scheduled_cents,
            is_trimmed=budget.is_trimmed,
            total_target_cents=budget.total_target_cents,
            total_spent_cents=budget.total_spent_cents,
            left_over_cents=budget.left_over_cents,
            lines=[BudgetLineRead.model_validate(line) for line in budget.lines],
        )
    )


@router.put("/targets/{category}", status_code=204)
async def update_target(
    category: AnyCategory, body: TargetUpdate, user: CurrentUser, session: Session
) -> None:
    if category in NOT_SPENDING:
        raise AppError(422, "not_spending", "Budgets only cover money you spend.")
    await check_category(session, user.id, category)
    await set_target(session, user.id, category, body.target_cents)
    await session.commit()


@router.delete("/targets/{category}", status_code=204)
async def remove_target(category: AnyCategory, user: CurrentUser, session: Session) -> None:
    await reset_target(session, user.id, category)
    await session.commit()
