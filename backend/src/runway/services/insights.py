import uuid
from dataclasses import dataclass
from datetime import date

from sqlalchemy.ext.asyncio import AsyncSession

from runway.domain.categories import Category
from runway.domain.periods import Month
from runway.domain.recurring import RecurringCharge, find_recurring
from runway.domain.spending import (
    MonthComparison,
    TypicalMonth,
    available_months,
    compare_with_previous,
    typical_month,
)
from runway.services.ledger import load_entries


@dataclass(frozen=True)
class Overview:
    months: list[Month]
    comparison: MonthComparison
    typical: TypicalMonth
    recurring: list[RecurringCharge]
    unsorted_count: int
    data_through: date


async def build_overview(
    session: AsyncSession, user_id: uuid.UUID, month: Month | None
) -> Overview | None:
    """None means there is nothing to show yet."""
    entries = await load_entries(session, user_id)
    if not entries:
        return None
    months = available_months(entries)
    data_through = max(entry.posted_on for entry in entries)
    return Overview(
        months=months,
        comparison=compare_with_previous(entries, month or months[0]),
        typical=typical_month(entries),
        recurring=find_recurring(entries, data_through),
        unsorted_count=sum(entry.category is Category.UNCATEGORIZED for entry in entries),
        data_through=data_through,
    )
