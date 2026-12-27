from datetime import date, timedelta

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict

from affordly.api.fields import MonthText
from affordly.auth import CurrentUser, Session
from affordly.domain.money_calendar import EventKind, RegularPay, money_calendar
from affordly.domain.pay import pay_summary
from affordly.domain.periods import Month, PayFrequency
from affordly.domain.upcoming import upcoming_bills
from affordly.errors import AppError
from affordly.services.affordability import Missing, assess, missing_details
from affordly.services.profile import has_no_pay_for_now
from affordly.services.snapshot import Snapshot, load_snapshot, today_for

router = APIRouter(prefix="/upcoming", tags=["insights"])

DAYS_AHEAD = 30
MONTHS_AHEAD = 12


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


class EventRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    day: date
    kind: EventKind
    name: str
    """Empty for a payday to come."""
    amount_cents: int
    is_done: bool
    """Seen in a statement. Otherwise it is what we expect."""
    is_estimate: bool


class StretchRead(BaseModel):
    """What one pay has to cover before the next."""

    model_config = ConfigDict(from_attributes=True)

    start: date
    end: date
    pay_cents: int
    bills_cents: int
    left_cents: int


class CalendarRead(BaseModel):
    month: str
    last_month: str
    """The last month we look ahead to."""
    knows_pay: bool
    events: list[EventRead]
    stretches: list[StretchRead]


def _regular_pay(money: Snapshot, today: date) -> RegularPay | None:
    """What the person told us, or else the paycheques we can see in the statements."""
    profile = money.profile
    if profile.pay_cents and profile.pay_frequency and profile.next_pay_date:
        frequency = PayFrequency(profile.pay_frequency)
        return RegularPay(profile.pay_cents, frequency, profile.next_pay_date)
    if has_no_pay_for_now(profile):
        return None
    for source in pay_summary(money.entries, today):
        if source.frequency and source.next_payday:
            return RegularPay(source.amount_cents, source.frequency, source.next_payday)
    return None


@router.get("/calendar")
async def read_calendar(
    user: CurrentUser, session: Session, month: MonthText | None = None
) -> CalendarRead:
    """Bills and paydays in one month, this one unless another is asked for."""
    today = today_for(user)
    last = Month.of(today).shift(MONTHS_AHEAD)
    chosen = Month.parse(month) if month else Month.of(today)
    if chosen > last:
        raise AppError(422, "too_far_ahead", "We only look one year ahead.")
    money = await load_snapshot(session, user.id, today)
    pay = _regular_pay(money, today)
    calendar = money_calendar(
        money.entries, money.payment_plan, money.recurring, pay, chosen, today
    )
    return CalendarRead(
        month=str(chosen),
        last_month=str(last),
        knows_pay=pay is not None,
        events=[EventRead.model_validate(event) for event in calendar.events],
        stretches=[StretchRead.model_validate(stretch) for stretch in calendar.stretches],
    )
