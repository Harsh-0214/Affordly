import uuid
from datetime import date

from fastapi import APIRouter
from pydantic import BaseModel

from affordly.api.fields import PositiveCents, ShortName
from affordly.auth import CurrentUser, Session
from affordly.domain.wishes import Decision
from affordly.services.snapshot import today_for
from affordly.services.wishes import (
    add_wish,
    decide,
    forget_wish,
    list_waiting,
    total_skipped,
)

router = APIRouter(prefix="/wishes", tags=["affordability"])


class WishInput(BaseModel):
    name: ShortName
    price_cents: PositiveCents


class WishRead(BaseModel):
    id: uuid.UUID
    name: str
    price_cents: int
    added_on: date
    ready_on: date
    days_left: int
    """Zero when it is time to decide."""


class WishList(BaseModel):
    waiting: list[WishRead]
    skipped_count: int
    skipped_cents: int


class DecisionInput(BaseModel):
    decision: Decision | None
    """Null takes the answer back."""


@router.get("")
async def read_wishes(user: CurrentUser, session: Session) -> WishList:
    today = today_for(user)
    count, cents = await total_skipped(session, user.id)
    return WishList(
        waiting=[
            WishRead(
                id=wish.id,
                name=wish.name,
                price_cents=wish.price_cents,
                added_on=wish.added_on,
                ready_on=wish.ready_on,
                days_left=max((wish.ready_on - today).days, 0),
            )
            for wish in await list_waiting(session, user.id)
        ],
        skipped_count=count,
        skipped_cents=cents,
    )


@router.post("", status_code=204)
async def create_wish(body: WishInput, user: CurrentUser, session: Session) -> None:
    await add_wish(session, user.id, body.name, body.price_cents, today_for(user))
    await session.commit()


@router.post("/{wish_id}/decision", status_code=204)
async def decide_on_wish(
    wish_id: uuid.UUID, body: DecisionInput, user: CurrentUser, session: Session
) -> None:
    await decide(session, user.id, wish_id, body.decision, today_for(user))
    await session.commit()


@router.delete("/{wish_id}", status_code=204)
async def delete_wish(wish_id: uuid.UUID, user: CurrentUser, session: Session) -> None:
    await forget_wish(session, user.id, wish_id)
    await session.commit()
