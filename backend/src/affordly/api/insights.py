from datetime import date
from typing import Annotated

from fastapi import APIRouter, Query
from pydantic import BaseModel, ConfigDict

from affordly.api.explanations import ExplanationRead, explanation_read
from affordly.api.fields import AnyCategory, MonthText
from affordly.api.worth import SidesRead
from affordly.auth import CurrentUser, Session
from affordly.domain.periods import Month
from affordly.domain.recap import RecapKind, month_recap
from affordly.domain.recurring import Rhythm
from affordly.domain.spending import MonthTotals, every_month, month_grid
from affordly.domain.tips import TipKind
from affordly.domain.week import ActionKind
from affordly.domain.year_recap import YearKind, year_recap
from affordly.services.insights import Overview, build_overview
from affordly.services.ledger import load_entries
from affordly.services.snapshot import today_for
from affordly.services.week import load_week

router = APIRouter(prefix="/insights", tags=["insights"])


class CategoryChangeRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    category: AnyCategory
    current_cents: int
    previous_cents: int
    change_cents: int


class CategoryWeekRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    category: AnyCategory
    cents: int
    usual_cents: int


class WeekActionRead(BaseModel):
    kind: ActionKind
    explanation: ExplanationRead
    how: str
    category: AnyCategory | None


class BiggestRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    merchant: str
    category: AnyCategory
    posted_on: date
    spent_cents: int


class WeekRead(BaseModel):
    start: date
    end: date
    spent_cents: int
    """Without the bills."""
    usual_cents: int | None
    bills_cents: int
    days: list[int]
    categories: list[CategoryWeekRead]
    biggest: BiggestRead | None
    sides: SidesRead
    action: WeekActionRead


class WeekResponse(BaseModel):
    week: WeekRead | None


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
    category: AnyCategory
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
    is_warning: bool
    """Something to watch, rather than a next step."""
    explanation: ExplanationRead
    suggestion: str
    """One small thing to try. It never contains figures."""


class MonthTotalsRead(BaseModel):
    month: str
    in_cents: int
    out_cents: int
    kept_cents: int
    is_partial: bool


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
    history: list[MonthTotalsRead]


class RecapLineRead(BaseModel):
    kind: RecapKind
    explanation: ExplanationRead


class RecapRead(BaseModel):
    month: str
    months: list[str]
    """Every month that has a recap, oldest first."""
    in_cents: int
    out_cents: int
    kept_cents: int
    lines: list[RecapLineRead]
    try_next: str
    try_category: AnyCategory | None


class RecapResponse(BaseModel):
    recap: RecapRead | None


class YearLineRead(BaseModel):
    kind: YearKind
    explanation: ExplanationRead


class YearRead(BaseModel):
    year: int
    years: list[int]
    """Every year that has a recap, oldest first."""
    is_whole: bool
    """False while months are still to come, or missing from the statements."""
    in_cents: int
    out_cents: int
    kept_cents: int
    months: list[MonthTotalsRead]
    lines: list[YearLineRead]


class YearResponse(BaseModel):
    recap: YearRead | None


class GridRow(BaseModel):
    category: AnyCategory
    cents: list[int]


class MonthGridRead(BaseModel):
    """One number for each month, oldest first, in every list."""

    months: list[str]
    rows: list[GridRow]
    in_cents: list[int]
    out_cents: list[int]


class OverviewResponse(BaseModel):
    insights: Insights | None


def _month_totals(totals: MonthTotals) -> MonthTotalsRead:
    return MonthTotalsRead(
        month=str(totals.month),
        in_cents=totals.in_cents,
        out_cents=totals.out_cents,
        kept_cents=totals.kept_cents,
        is_partial=totals.is_partial,
    )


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
            TipRead(
                kind=tip.kind,
                is_warning=tip.is_warning,
                explanation=explanation_read(tip.segments, tip.facts),
                suggestion=tip.suggestion,
            )
            for tip in overview.tips
        ],
        history=[_month_totals(totals) for totals in overview.history],
    )


@router.get("/overview")
async def read_overview(
    user: CurrentUser, session: Session, month: MonthText | None = None
) -> OverviewResponse:
    chosen = Month.parse(month) if month else None
    overview = await build_overview(session, user.id, chosen, today_for(user))
    return OverviewResponse(insights=_to_insights(overview) if overview else None)


@router.get("/months")
async def read_months(user: CurrentUser, session: Session) -> MonthGridRead:
    grid = month_grid(await load_entries(session, user.id))
    return MonthGridRead(
        months=[str(month) for month in grid.months],
        rows=[GridRow(category=category, cents=cents) for category, cents in grid.rows],
        in_cents=grid.in_cents,
        out_cents=grid.out_cents,
    )


@router.get("/recap")
async def read_recap(
    user: CurrentUser, session: Session, month: MonthText | None = None
) -> RecapResponse:
    """How a finished month went, the newest one unless another is asked for."""
    entries = await load_entries(session, user.id)
    recap = month_recap(entries, every_month(entries), Month.parse(month) if month else None)
    if recap is None:
        return RecapResponse(recap=None)
    return RecapResponse(
        recap=RecapRead(
            month=str(recap.totals.month),
            months=[str(known) for known in recap.months],
            in_cents=recap.totals.in_cents,
            out_cents=recap.totals.out_cents,
            kept_cents=recap.totals.kept_cents,
            lines=[
                RecapLineRead(
                    kind=line.kind, explanation=explanation_read(line.segments, line.facts)
                )
                for line in recap.lines
            ],
            try_next=recap.try_next,
            try_category=recap.try_category,
        )
    )


@router.get("/year")
async def read_year(
    user: CurrentUser,
    session: Session,
    year: Annotated[int | None, Query(ge=2000, le=2100)] = None,
) -> YearResponse:
    """How a year went so far, the newest one unless another is asked for."""
    entries = await load_entries(session, user.id)
    recap = year_recap(entries, every_month(entries), year)
    if recap is None:
        return YearResponse(recap=None)
    return YearResponse(
        recap=YearRead(
            year=recap.year,
            years=recap.years,
            is_whole=recap.is_whole,
            in_cents=recap.in_cents,
            out_cents=recap.out_cents,
            kept_cents=recap.in_cents - recap.out_cents,
            months=[_month_totals(totals) for totals in recap.months],
            lines=[
                YearLineRead(
                    kind=line.kind, explanation=explanation_read(line.segments, line.facts)
                )
                for line in recap.lines
            ],
        )
    )


@router.get("/week")
async def read_week(user: CurrentUser, session: Session) -> WeekResponse:
    """The newest seven days that the statements cover, and one thing to do about them."""
    week = await load_week(session, user.id, today_for(user))
    if week is None:
        return WeekResponse(week=None)
    action = week.action
    return WeekResponse(
        week=WeekRead(
            start=week.start,
            end=week.end,
            spent_cents=week.spent_cents,
            usual_cents=week.usual_cents,
            bills_cents=week.bills_cents,
            days=week.days,
            categories=[CategoryWeekRead.model_validate(found) for found in week.categories],
            biggest=BiggestRead.model_validate(week.biggest) if week.biggest else None,
            sides=SidesRead.model_validate(week.sides),
            action=WeekActionRead(
                kind=action.kind,
                explanation=explanation_read(action.segments, action.facts),
                how=action.how,
                category=action.category,
            ),
        )
    )
