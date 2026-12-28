import uuid
from datetime import date

from fastapi import APIRouter
from pydantic import BaseModel

from affordly.api.fields import PositiveCents
from affordly.api.transactions import DepositRead
from affordly.auth import CurrentUser, Session
from affordly.services.refunds import expect_refund, forget_refund, settle_refund, waiting_for
from affordly.services.snapshot import today_for

router = APIRouter(prefix="/refunds", tags=["transactions"])


class RefundInput(BaseModel):
    amount_cents: PositiveCents


class RefundRead(BaseModel):
    transaction_id: uuid.UUID
    amount_cents: int
    description: str
    posted_on: date
    asked_on: date
    days: int
    is_late: bool
    """It has taken long enough to ask the shop about it."""
    deposit: DepositRead | None
    """Money that came in and looks like it."""


class RefundList(BaseModel):
    items: list[RefundRead]
    total_cents: int


class MoneyIsBack(BaseModel):
    deposit_id: uuid.UUID | None = None
    """The money itself, so it comes off the purchase and does not count as income."""


@router.get("")
async def read_refunds(user: CurrentUser, session: Session) -> RefundList:
    """Refunds that are still on their way."""
    waiting = await waiting_for(session, user.id, today_for(user))
    return RefundList(
        total_cents=sum(found.refund.amount_cents for found in waiting),
        items=[
            RefundRead(
                transaction_id=found.bought.id,
                amount_cents=found.refund.amount_cents,
                description=found.bought.description,
                posted_on=found.bought.posted_on,
                asked_on=found.refund.asked_on,
                days=found.days,
                is_late=found.is_late,
                deposit=DepositRead.model_validate(found.deposit, from_attributes=True)
                if found.deposit
                else None,
            )
            for found in waiting
        ],
    )


@router.put("/{transaction_id}", status_code=204)
async def start_refund(
    transaction_id: uuid.UUID, body: RefundInput, user: CurrentUser, session: Session
) -> None:
    """The person returned this purchase, or part of it."""
    await expect_refund(session, user.id, transaction_id, body.amount_cents, today_for(user))
    await session.commit()


@router.delete("/{transaction_id}", status_code=204)
async def stop_refund(transaction_id: uuid.UUID, user: CurrentUser, session: Session) -> None:
    await forget_refund(session, user.id, transaction_id)
    await session.commit()


@router.post("/{transaction_id}/back", status_code=204)
async def refund_is_back(
    transaction_id: uuid.UUID, body: MoneyIsBack, user: CurrentUser, session: Session
) -> None:
    await settle_refund(session, user.id, transaction_id, today_for(user), body.deposit_id)
    await session.commit()
