import uuid
from collections.abc import Mapping

from sqlalchemy import delete, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from affordly.domain.payments import Payment, PaymentFrequency
from affordly.errors import AppError, not_found
from affordly.models import ScheduledPayment

MAX_PAYMENTS_PER_USER = 100


async def load_payments(session: AsyncSession, user_id: uuid.UUID) -> list[Payment]:
    rows = await session.scalars(
        select(ScheduledPayment)
        .where(ScheduledPayment.user_id == user_id)
        .order_by(ScheduledPayment.first_date, ScheduledPayment.id)
    )
    return [
        Payment(str(p.id), p.name, p.amount_cents, PaymentFrequency(p.frequency), p.first_date)
        for p in rows
    ]


async def add_payment(
    session: AsyncSession, user_id: uuid.UUID, values: Mapping[str, object]
) -> None:
    existing = await session.scalar(
        select(func.count())
        .select_from(ScheduledPayment)
        .where(ScheduledPayment.user_id == user_id)
    )
    if (existing or 0) >= MAX_PAYMENTS_PER_USER:
        raise AppError(422, "too_many_payments", "You have reached the limit of 100 payments.")
    session.add(ScheduledPayment(user_id=user_id, **values))


async def change_payment(
    session: AsyncSession, user_id: uuid.UUID, payment_id: uuid.UUID, values: Mapping[str, object]
) -> None:
    changed = await session.scalar(
        update(ScheduledPayment)
        .where(ScheduledPayment.id == payment_id, ScheduledPayment.user_id == user_id)
        .values(**values)
        .returning(ScheduledPayment.id)
    )
    if changed is None:
        raise not_found("payment")


async def remove_payment(session: AsyncSession, user_id: uuid.UUID, payment_id: uuid.UUID) -> None:
    removed = await session.scalar(
        delete(ScheduledPayment)
        .where(ScheduledPayment.id == payment_id, ScheduledPayment.user_id == user_id)
        .returning(ScheduledPayment.id)
    )
    if removed is None:
        raise not_found("payment")
