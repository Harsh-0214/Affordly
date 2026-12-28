import uuid

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict

from affordly.api.fields import AnyCategory
from affordly.auth import CurrentUser, Session
from affordly.domain.quick_add import quick_add
from affordly.services.snapshot import load_snapshot, today_for

router = APIRouter(prefix="/quick-add", tags=["transactions"])


class UsualRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    merchant: str
    category: AnyCategory
    amount_cents: int


class QuickAddRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    usuals: list[UsualRead]
    """Shops they go to often, each with its usual price."""
    categories: list[AnyCategory]
    """The ones they use, most often first."""
    account_id: uuid.UUID | None
    """Where they spend from most."""


@router.get("")
async def read_quick_add(user: CurrentUser, session: Session) -> QuickAddRead:
    today = today_for(user)
    money = await load_snapshot(session, user.id, today)
    bills = {charge.merchant for charge in money.recurring}
    return QuickAddRead.model_validate(quick_add(money.entries, bills, today))
