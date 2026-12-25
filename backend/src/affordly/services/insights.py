import uuid
from dataclasses import dataclass
from datetime import date

from sqlalchemy.ext.asyncio import AsyncSession

from affordly.domain.categories import Category
from affordly.domain.periods import Month
from affordly.domain.recurring import RecurringCharge
from affordly.domain.spending import (
    MonthComparison,
    MonthTotals,
    TypicalMonth,
    available_months,
    compare_with_previous,
    monthly_totals,
)
from affordly.domain.tips import Tip, TipInput, find_tips
from affordly.services.snapshot import load_snapshot
from affordly.services.worth import load_review


@dataclass(frozen=True)
class Overview:
    months: list[Month]
    comparison: MonthComparison
    typical: TypicalMonth
    recurring: list[RecurringCharge]
    unsorted_count: int
    data_through: date
    tips: list[Tip]
    history: list[MonthTotals]


async def build_overview(
    session: AsyncSession, user_id: uuid.UUID, month: Month | None, today: date
) -> Overview | None:
    """None means there is nothing to show yet."""
    money = await load_snapshot(session, user_id, today)
    if money.data_through is None:
        return None
    months = available_months(money.entries)
    review = await load_review(session, user_id, money)
    comparison = compare_with_previous(money.entries, month or months[0])
    return Overview(
        months=months,
        comparison=comparison,
        typical=money.typical,
        recurring=money.recurring,
        unsorted_count=sum(entry.category == Category.UNCATEGORIZED for entry in money.entries),
        data_through=money.data_through,
        tips=find_tips(
            TipInput(
                comparison=comparison,
                typical=money.typical.by_category,
                recurring=money.recurring,
                income_cents=money.income_cents,
                goals=money.goals,
                as_of=today,
                wasted_monthly_cents=review.waste_cents,
            )
        ),
        history=monthly_totals(money.entries),
    )
