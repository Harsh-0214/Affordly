"""Pay from work that we found. Nothing here changes the profile's pay: only a person does."""

from datetime import date
from typing import Annotated

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict, Field

from affordly.api.fields import PositiveCents
from affordly.auth import CurrentUser, Session
from affordly.domain.pay import employer_key
from affordly.domain.periods import PayFrequency
from affordly.services.pay import find_pay_sources
from affordly.services.profile import save_profile
from affordly.services.snapshot import today_for

router = APIRouter(prefix="/pay", tags=["pay"])


class PaySourceRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    name: str
    """Empty when the bank gives no name."""
    amount_cents: int
    frequency: PayFrequency | None
    last_payday: date
    next_payday: date | None
    varies: bool


class PayOffer(PaySourceRead):
    """Pay we are sure enough about to fill in."""

    frequency: PayFrequency
    next_payday: date


class PayRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    sources: list[PaySourceRead]
    offer: PayOffer | None


class PayDecline(BaseModel):
    amount_cents: PositiveCents
    """The amount the person was shown and said no to."""
    name: Annotated[str, Field(max_length=80)] | None = None
    """Who pays it, as we showed it. Other employers can still be asked about."""


@router.get("")
async def read_pay(user: CurrentUser, session: Session) -> PayRead:
    return PayRead.model_validate(await find_pay_sources(session, user.id, today_for(user)))


@router.post("/decline")
async def decline_pay(body: PayDecline, user: CurrentUser, session: Session) -> PayRead:
    """Stop asking, until the pay moves by more than 10%."""
    await save_profile(
        session,
        user.id,
        {
            "declined_pay_cents": body.amount_cents,
            "declined_pay_from": None if body.name is None else employer_key(body.name),
        },
    )
    await session.commit()
    return await read_pay(user, session)
