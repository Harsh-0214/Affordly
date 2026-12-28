import uuid
from datetime import date

from sqlalchemy.ext.asyncio import AsyncSession

from affordly.domain.week import Week, WeekInput, weekly_check
from affordly.services.budget import chosen_limits
from affordly.services.snapshot import load_snapshot
from affordly.services.splits import still_owed


async def load_week(session: AsyncSession, user_id: uuid.UUID, today: date) -> Week | None:
    money = await load_snapshot(session, user_id, today)
    owed = await still_owed(session, user_id)
    return weekly_check(
        WeekInput(
            entries=money.entries,
            bill_merchants={charge.merchant for charge in money.recurring if charge.is_active},
            limits=await chosen_limits(session, user_id),
            friends_who_paid=sum(found.deposit is not None for found in owed),
            goal=next((goal.name for goal in money.goals if goal.remaining_cents), None),
            as_of=today,
        )
    )
