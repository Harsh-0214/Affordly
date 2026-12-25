from datetime import date

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict

from runway.api.fields import MonthText
from runway.auth import CurrentUser, Session
from runway.domain.categories import Category
from runway.domain.periods import Month
from runway.domain.recurring import Rhythm
from runway.services.insights import Overview, build_overview

router = APIRouter(prefix="/insights", tags=["insights"])


class CategoryChangeRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    category: Category
    current_cents: int
    previous_cents: int
    change_cents: int


class ComparisonRead(BaseModel):
    month: str
    through_day: int
    is_partial: bool
    has_previous: bool
    current_cents: int
    previous_cents: int
    categories: list[CategoryChangeRead]


class RecurringRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    merchant: str
    category: Category
    rhythm: Rhythm
    latest_cents: int
    monthly_cents: int
    charge_count: int
    last_charged: date
    next_expected: date
    is_active: bool
    increase_cents: int


class Insights(BaseModel):
    months: list[str]
    comparison: ComparisonRead
    typical_month_cents: int
    typical_months_used: int
    recurring: list[RecurringRead]
    recurring_monthly_cents: int
    unsorted_count: int
    data_through: date


class OverviewResponse(BaseModel):
    insights: Insights | None


def _to_insights(overview: Overview) -> Insights:
    comparison = overview.comparison
    return Insights(
        months=[str(month) for month in overview.months],
        comparison=ComparisonRead(
            month=str(comparison.month),
            through_day=comparison.through_day,
            is_partial=comparison.is_partial,
            has_previous=comparison.has_previous,
            current_cents=comparison.current_cents,
            previous_cents=comparison.previous_cents,
            categories=[CategoryChangeRead.model_validate(c) for c in comparison.categories],
        ),
        typical_month_cents=overview.typical.total_cents,
        typical_months_used=overview.typical.months,
        recurring=[RecurringRead.model_validate(charge) for charge in overview.recurring],
        recurring_monthly_cents=sum(c.monthly_cents for c in overview.recurring if c.is_active),
        unsorted_count=overview.unsorted_count,
        data_through=overview.data_through,
    )


@router.get("/overview")
async def read_overview(
    user: CurrentUser, session: Session, month: MonthText | None = None
) -> OverviewResponse:
    overview = await build_overview(session, user.id, Month.parse(month) if month else None)
    return OverviewResponse(insights=_to_insights(overview) if overview else None)
