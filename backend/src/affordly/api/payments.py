import uuid
from datetime import date

from fastapi import APIRouter
from pydantic import BaseModel

from affordly.api.fields import PositiveCents, RecentDate, ShortName
from affordly.auth import CurrentUser, Session
from affordly.domain.payments import PaymentFrequency
from affordly.services.payments import add_payment, change_payment, remove_payment
from affordly.services.snapshot import load_snapshot, today_for

router = APIRouter(prefix="/payments", tags=["payments"])


class PaymentInput(BaseModel):
    name: ShortName
    amount_cents: PositiveCents
    frequency: PaymentFrequency
    first_date: RecentDate


class PaymentRead(BaseModel):
    id: uuid.UUID
    name: str
    amount_cents: int
    frequency: PaymentFrequency
    first_date: date
    next_date: date | None
    monthly_cents: int
    set_aside_cents: int
    in_statements: bool


class PaymentList(BaseModel):
    payments: list[PaymentRead]
    monthly_total_cents: int
    set_aside_total_cents: int


@router.get("")
async def read_payments(user: CurrentUser, session: Session) -> PaymentList:
    plan = (await load_snapshot(session, user.id, today_for(user))).payment_plan
    return PaymentList(
        payments=[
            PaymentRead(
                id=uuid.UUID(planned.payment.id),
                name=planned.payment.name,
                amount_cents=planned.payment.amount_cents,
                frequency=planned.payment.frequency,
                first_date=planned.payment.first_date,
                next_date=planned.next_date,
                monthly_cents=planned.monthly_cents,
                set_aside_cents=planned.set_aside_cents,
                in_statements=planned.in_statements,
            )
            for planned in plan.payments
        ],
        monthly_total_cents=plan.monthly_cents,
        set_aside_total_cents=plan.set_aside_cents,
    )


@router.post("", status_code=204)
async def create_payment(body: PaymentInput, user: CurrentUser, session: Session) -> None:
    await add_payment(session, user.id, body.model_dump())
    await session.commit()


@router.put("/{payment_id}", status_code=204)
async def update_payment(
    payment_id: uuid.UUID, body: PaymentInput, user: CurrentUser, session: Session
) -> None:
    await change_payment(session, user.id, payment_id, body.model_dump())
    await session.commit()


@router.delete("/{payment_id}", status_code=204)
async def delete_payment(payment_id: uuid.UUID, user: CurrentUser, session: Session) -> None:
    await remove_payment(session, user.id, payment_id)
    await session.commit()
