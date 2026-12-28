import uuid
from datetime import date

from sqlalchemy.ext.asyncio import AsyncSession

from affordly.domain.week import Week, WeekInput, weekly_check
from affordly.services.budget import chosen_limits
from affordly.services.refunds import waiting_for
from affordly.services.sides import load_judge
from affordly.services.snapshot import load_snapshot
from affordly.services.splits import still_owed


async def load_week(session: AsyncSession, user_id: uuid.UUID, today: date) -> Week | None:
    money = await load_snapshot(session, user_id, today)
    owed = await still_owed(session, user_id)
    refunds = await waiting_for(session, user_id, today)
    return weekly_check(
        WeekInput(
            entries=money.entries,
            bill_merchants={charge.merchant for charge in money.recurring if charge.is_active},
            limits=await chosen_limits(session, user_id),
            friends_who_paid=sum(found.deposit is not None for found in owed),
            goal=next((goal.name for goal in money.goals if goal.remaining_cents), None),
            as_of=today,
            judge=await load_judge(session, user_id),
            refund_back=next((r.bought.merchant_key for r in refunds if r.deposit), None),
            refund_late=next((r.bought.merchant_key for r in refunds if r.is_late), None),
        )
    )
