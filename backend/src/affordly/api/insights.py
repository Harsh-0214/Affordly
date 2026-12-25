from datetime import date

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict

from affordly.api.explanations import ExplanationRead, explanation_read
from affordly.api.fields import MonthText
from affordly.auth import CurrentUser, Session
from affordly.domain.categories import Category
from affordly.domain.periods import Month
from affordly.domain.recurring import Rhythm
from affordly.domain.tips import TipKind
from affordly.services.insights import Overview, build_overview
from affordly.services.snapshot import today_for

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
    current_running_cents: list[int]
    previous_running_cents: list[int]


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


class TipRead(BaseModel):
    kind: TipKind
    explanation: ExplanationRead


class Insights(BaseModel):
    months: list[str]
    comparison: ComparisonRead
    typical_month_cents: int
    typical_months_used: int
    recurring: list[RecurringRead]
    recurring_monthly_cents: int
    unsorted_count: int
    data_through: date
    tips: list[TipRead]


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
            current_running_cents=comparison.current_running_cents,
            previous_running_cents=comparison.previous_running_cents,
        ),
        typical_month_cents=overview.typical.total_cents,
        typical_months_used=overview.typical.months,
        recurring=[RecurringRead.model_validate(charge) for charge in overview.recurring],
        recurring_monthly_cents=sum(c.monthly_cents for c in overview.recurring if c.is_active),
        unsorted_count=overview.unsorted_count,
        data_through=overview.data_through,
        tips=[
            TipRead(kind=tip.kind, explanation=explanation_read(tip.segments, tip.facts))
            for tip in overview.tips
        ],
    )


@router.get("/overview")
async def read_overview(
    user: CurrentUser, session: Session, month: MonthText | None = None
) -> OverviewResponse:
    chosen = Month.parse(month) if month else None
    overview = await build_overview(session, user.id, chosen, today_for(user))
    return OverviewResponse(insights=_to_insights(overview) if overview else None)
