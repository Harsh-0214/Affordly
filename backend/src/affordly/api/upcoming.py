from datetime import date, timedelta

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict

from affordly.auth import CurrentUser, Session
from affordly.domain.upcoming import upcoming_bills
from affordly.services.affordability import Missing, assess, missing_details
from affordly.services.snapshot import load_snapshot, today_for

router = APIRouter(prefix="/upcoming", tags=["insights"])

DAYS_AHEAD = 30


class BillRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    name: str
    due: date
    amount_cents: int
    is_estimate: bool


class SafeToSpend(BaseModel):
    """What is left after bills, usual spending, card debt and the cushion."""

    cents: int
    through: date
    next_payday: date | None
    """None when there is no regular pay. We then look 30 days ahead."""


class Upcoming(BaseModel):
    through: date
    bills: list[BillRead]
    total_cents: int
    safe: SafeToSpend | None
    missing: list[Missing]


@router.get("")
async def read_upcoming(user: CurrentUser, session: Session) -> Upcoming:
    today = today_for(user)
    snapshot = await load_snapshot(session, user.id, today)
    through = today + timedelta(days=DAYS_AHEAD)
    bills = upcoming_bills(snapshot.payment_plan, snapshot.recurring, today, through)
    # The same sum as "Can I afford this?", so the two pages never disagree.
    result = assess(snapshot, 0)
    return Upcoming(
        through=through,
        bills=[BillRead.model_validate(bill) for bill in bills],
        total_cents=sum(bill.amount_cents for bill in bills),
        safe=SafeToSpend(
            cents=result.answer.spare_now_cents,
            through=result.money.through,
            next_payday=result.money.through if result.money.has_payday else None,
        )
        if result
        else None,
        missing=missing_details(snapshot),
    )
