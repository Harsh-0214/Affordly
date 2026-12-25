import secrets
import uuid
from datetime import datetime, timedelta

from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession

from affordly.auth import UserManager
from affordly.domain.demo import PAY_CENTS, build_demo
from affordly.domain.house import Province
from affordly.domain.periods import PayFrequency, add_months, today_in
from affordly.models import AccessToken, Profile, SavedHousePlan, SavingsGoal, User
from affordly.services.ledger import add_rows, find_or_create_account


async def create_demo_user(
    session: AsyncSession, manager: UserManager, *, time_zone: str, hours: int, now: datetime
) -> User:
    """A throwaway account with made-up data."""
    user = User(
        email=f"demo-{uuid.uuid4()}@demo.invalid",
        hashed_password=manager.password_helper.hash(secrets.token_urlsafe(32)),
        is_demo=True,
        expires_at=now + timedelta(hours=hours),
        time_zone=time_zone,
    )
    session.add(user)
    await session.flush()

    today = today_in(time_zone, now)
    demo = build_demo(today)
    for name, kind, rows in (
        ("Everyday chequing", "chequing", demo.chequing),
        ("Visa card", "credit_card", demo.card),
    ):
        account = await find_or_create_account(session, user.id, name, kind)
        await add_rows(session, user.id, account, rows)
    session.add(
        Profile(
            user_id=user.id,
            pay_cents=PAY_CENTS,
            pay_frequency=PayFrequency.BIWEEKLY,
            next_pay_date=demo.next_pay_date,
            cash_cents=386_000,
            cash_updated_on=today,
            cushion_cents=150_000,
        )
    )
    session.add_all(
        SavingsGoal(
            user_id=user.id,
            name=name,
            target_cents=target,
            saved_cents=saved,
            monthly_cents=monthly,
            deadline=deadline,
        )
        for name, target, saved, monthly, deadline in (
            ("Trip to Halifax", 240_000, 90_000, 25_000, add_months(today, 7)),
            ("Rainy day fund", 600_000, 180_000, 15_000, None),
        )
    )
    session.add(
        SavedHousePlan(
            user_id=user.id,
            price_cents=43_500_000,
            province=Province.ON,
            saved_cents=2_100_000,
            monthly_cents=30_000,
            down_payment_cents=None,
            gross_income_cents=10_400_000,
            debt_cents=32_000,
            rate_bps=459,
            amortization_years=25,
            first_home_or_new=True,
            property_tax_cents=None,
            heating_cents=None,
            condo_fee_cents=0,
        )
    )
    await session.commit()
    return user


async def delete_expired(session: AsyncSession, now: datetime, session_days: int) -> None:
    """Old demos go with everything in them. Old sessions no longer work, so they go too."""
    await session.execute(delete(User).where(User.is_demo, User.expires_at < now))
    oldest = now - timedelta(days=session_days)
    await session.execute(delete(AccessToken).where(AccessToken.__table__.c.created_at < oldest))
    await session.commit()
