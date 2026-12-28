import uuid
from datetime import date

from fastapi import APIRouter
from pydantic import BaseModel

from affordly.api.fields import AnyCategory, Cents, PositiveCents, RecentDate, ShortName
from affordly.auth import CurrentUser, Session
from affordly.domain.goals import GoalStatus, project_goal
from affordly.domain.spending import room_to_trim
from affordly.services.goals import add_deposit, add_goal, change_goal, remove_goal
from affordly.services.profile import has_no_pay_for_now
from affordly.services.snapshot import load_snapshot, today_for

router = APIRouter(prefix="/goals", tags=["goals"])


class GoalInput(BaseModel):
    name: ShortName
    target_cents: PositiveCents
    saved_cents: Cents = 0
    monthly_cents: Cents = 0
    deadline: RecentDate | None = None


class GoalRead(BaseModel):
    id: uuid.UUID
    name: str
    target_cents: int
    saved_cents: int
    monthly_cents: int
    deadline: date | None
    status: GoalStatus
    percent: int
    remaining_cents: int
    required_monthly_cents: int | None
    projected_date: date | None


class TrimRead(BaseModel):
    category: AnyCategory
    usual_cents: int


class GoalList(BaseModel):
    goals: list[GoalRead]
    monthly_total_cents: int
    house_monthly_cents: int
    monthly_available_cents: int | None
    usual_month_cents: int | None
    """What a month costs, to size a rainy day fund by. None without statements."""
    has_no_pay_for_now: bool
    """Between jobs, so saving can wait."""
    could_trim: list[TrimRead]
    """What a usual month has room in, biggest first, to try out what less of it would do."""


class Deposit(BaseModel):
    amount_cents: PositiveCents


@router.get("")
async def read_goals(user: CurrentUser, session: Session) -> GoalList:
    """Goals, plus what is left each month before any goal saving, if we know pay and spending."""
    money = await load_snapshot(session, user.id, today_for(user))
    available = None
    if money.income_cents is not None and money.data_through is not None:
        available = (
            money.income_cents - money.typical.total_cents - money.payment_plan.monthly_cents
        )
    goals = []
    for goal in money.goals:
        projection = project_goal(goal, money.today)
        goals.append(
            GoalRead(
                id=uuid.UUID(goal.id),
                name=goal.name,
                target_cents=goal.target_cents,
                saved_cents=goal.saved_cents,
                monthly_cents=goal.monthly_cents,
                deadline=goal.deadline,
                status=projection.status,
                percent=projection.percent,
                remaining_cents=projection.remaining_cents,
                required_monthly_cents=projection.required_monthly_cents,
                projected_date=projection.projected_date,
            )
        )
    return GoalList(
        goals=goals,
        monthly_total_cents=money.goal_saving_cents,
        house_monthly_cents=money.house_goal.active_monthly_cents if money.house_goal else 0,
        monthly_available_cents=available,
        usual_month_cents=money.typical.total_cents if money.data_through else None,
        has_no_pay_for_now=has_no_pay_for_now(money.profile),
        could_trim=[
            TrimRead(category=category, usual_cents=cents)
            for category, cents in room_to_trim(money.typical.by_category, money.needs)
        ],
    )


@router.post("", status_code=204)
async def create_goal(body: GoalInput, user: CurrentUser, session: Session) -> None:
    await add_goal(session, user.id, body.model_dump())
    await session.commit()


@router.put("/{goal_id}", status_code=204)
async def update_goal(
    goal_id: uuid.UUID, body: GoalInput, user: CurrentUser, session: Session
) -> None:
    await change_goal(session, user.id, goal_id, body.model_dump())
    await session.commit()


@router.post("/{goal_id}/deposits", status_code=204)
async def deposit(goal_id: uuid.UUID, body: Deposit, user: CurrentUser, session: Session) -> None:
    await add_deposit(session, user.id, goal_id, body.amount_cents)
    await session.commit()


@router.delete("/{goal_id}", status_code=204)
async def delete_goal(goal_id: uuid.UUID, user: CurrentUser, session: Session) -> None:
    await remove_goal(session, user.id, goal_id)
    await session.commit()
