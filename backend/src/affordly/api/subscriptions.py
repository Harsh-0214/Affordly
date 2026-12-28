from datetime import date

from fastapi import APIRouter
from pydantic import BaseModel

from affordly.api.insights import RecurringRead
from affordly.auth import CurrentUser, Session
from affordly.domain.subscriptions import subscriptions
from affordly.domain.worth import Opinion
from affordly.services.sides import load_opinions
from affordly.services.snapshot import load_snapshot, today_for

router = APIRouter(prefix="/subscriptions", tags=["insights"])


class SubscriptionRead(RecurringRead):
    yearly_cents: int
    since: date
    """The first charge in the statements."""
    paid_cents: int
    """Everything paid since then."""
    rose_on: date | None
    """The first charge at the higher price, if the last change made it dearer."""
    rise_yearly_cents: int
    is_need: bool
    opinion: Opinion | None


class SubscriptionList(BaseModel):
    items: list[SubscriptionRead]
    """Dearest over a year first, those that stopped last."""
    monthly_cents: int
    yearly_cents: int


@router.get("")
async def read_subscriptions(user: CurrentUser, session: Session) -> SubscriptionList:
    """Everything that is paid again and again."""
    money = await load_snapshot(session, user.id, today_for(user))
    opinions = await load_opinions(session, user.id)
    found = subscriptions(money.entries, money.recurring, money.needs)
    active = [item for item in found if item.charge.is_active]
    return SubscriptionList(
        items=[
            SubscriptionRead(
                **vars(item.charge),
                increase_cents=item.charge.increase_cents,
                yearly_cents=item.yearly_cents,
                since=item.since,
                paid_cents=item.paid_cents,
                rose_on=item.rose_on,
                rise_yearly_cents=item.rise_yearly_cents,
                is_need=item.is_need,
                opinion=opinions.get(item.charge.merchant),
            )
            for item in found
        ],
        monthly_cents=sum(item.charge.monthly_cents for item in active),
        yearly_cents=sum(item.yearly_cents for item in active),
    )
