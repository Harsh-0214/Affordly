import secrets
import uuid
from datetime import date, datetime, timedelta
from decimal import Decimal

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from affordly.auth import UserManager
from affordly.domain.accounts import AccountKind
from affordly.domain.categories import Category
from affordly.domain.demo import PAY_CENTS, build_demo
from affordly.domain.house import Province
from affordly.domain.ledger import Rating
from affordly.domain.payments import PaymentFrequency
from affordly.domain.periods import PayFrequency, add_months, today_in
from affordly.domain.sorting import SORTER_VERSION
from affordly.domain.splits import owed_part, own_part
from affordly.domain.statements import StatementRow
from affordly.domain.wishes import Decision, ready_on
from affordly.domain.work import WorkStatus
from affordly.models import (
    AccessToken,
    Holding,
    Profile,
    RateLimitCount,
    SavedHousePlan,
    SavingsGoal,
    ScheduledPayment,
    Transaction,
    User,
    Wish,
)
from affordly.services.accounts import AccountDetails, record_balance, save_account
from affordly.services.investments import HoldingDetails, save_holdings
from affordly.services.ledger import add_rows, find_or_create_account
from affordly.services.refunds import expect_refund
from affordly.services.splits import split

TO_SAVINGS_CENTS = 18_000
TO_TFSA_CENTS = 45_000
TFSA_BEFORE = (2_005_000, 1_845_000, 1_870_000, 1_731_000, 1_690_000, 1_542_000)
"""What the TFSA was worth one month ago, two months ago and so on."""
DAY_CHANGES = {"XEQT": 9_300, "VFV": 5_040, "SHOP": -2_640}
WISHES = (
    ("Noise-cancelling headphones", 349_00, 15, None),
    ("Air fryer", 119_00, 2, None),
    ("Smart watch", 299_00, 40, Decision.SKIPPED),
    ("Concert tee", 48_00, 25, Decision.SKIPPED),
)
"""What it is, what it costs, how many days ago it was added, and what they decided."""


def money_moved(chequing: list[StatementRow]) -> tuple[list[StatementRow], list[StatementRow]]:
    """A little goes to savings and the TFSA on each payday. Both sides of it, by account."""
    paydays = [row.posted_on for row in chequing if row.amount_cents == PAY_CENTS]
    out = [
        StatementRow(day, name, -cents)
        for day in paydays
        for name, cents in (
            ("TRANSFER TO SAVINGS", TO_SAVINGS_CENTS),
            ("TRANSFER TO TFSA", TO_TFSA_CENTS),
        )
    ]
    into = [StatementRow(day, "TRANSFER FROM CHEQUING", TO_SAVINGS_CENTS) for day in paydays]
    return out, into


async def share_a_meal(session: AsyncSession, user_id: uuid.UUID) -> None:
    """The newest dinner out was for two, so there is a split purchase to look at."""
    dinner = await session.scalar(
        select(Transaction)
        .where(
            Transaction.user_id == user_id,
            Transaction.category == Category.DINING,
            Transaction.amount_cents <= -2_000,
        )
        .order_by(Transaction.posted_on.desc(), Transaction.id)
        .limit(1)
    )
    if dinner:
        half = -dinner.amount_cents // 2
        parts = [own_part(-dinner.amount_cents - half, Category.DINING), owed_part(half, "Sam")]
        await split(session, user_id, dinner.id, parts)


GOOD_BUYS = ("KINTON RAMEN", "INDIGO", "CINEPLEX")
REGRETS = ("UBER EATS", "AMAZON.CA", "WINNERS")
MOST_REGRETS = 6


async def rate_purchases(session: AsyncSession, user_id: uuid.UUID) -> None:
    """Some answers to begin with, so the good and the bad look different from the first page."""
    bought = await session.scalars(
        select(Transaction)
        .where(Transaction.user_id == user_id, Transaction.amount_cents < 0)
        .order_by(Transaction.posted_on.desc(), Transaction.id)
    )
    regrets = 0
    for item in bought:
        if item.description.startswith(GOOD_BUYS):
            item.verdict = Rating.GOOD
        elif item.description.startswith(REGRETS) and regrets < MOST_REGRETS:
            item.verdict = Rating.BAD
            regrets += 1


async def return_something(session: AsyncSession, user_id: uuid.UUID, today: date) -> None:
    """One thing went back to the shop a few days ago, and the money is still on its way."""
    asked_on = today - timedelta(days=6)
    bought = await session.scalar(
        select(Transaction)
        .where(
            Transaction.user_id == user_id,
            Transaction.category == Category.SHOPPING,
            Transaction.amount_cents < 0,
            Transaction.posted_on <= asked_on,
        )
        .order_by(Transaction.posted_on.desc(), Transaction.id)
        .limit(1)
    )
    if bought:
        await expect_refund(session, user_id, bought.id, -bought.amount_cents, asked_on)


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
        sorted_version=SORTER_VERSION,
    )
    session.add(user)
    await session.flush()

    today = today_in(time_zone, now)
    demo = build_demo(today)
    moved_out, moved_in = money_moved(demo.chequing)
    for name, kind, rows, balance in (
        ("Everyday chequing", AccountKind.CHEQUING, [*demo.chequing, *moved_out], 449_000),
        ("Visa card", AccountKind.CREDIT_CARD, demo.card, 63_000),
    ):
        account = await find_or_create_account(session, user.id, name, kind)
        account.balance_cents, account.balance_updated_on = balance, today
        await record_balance(session, account, balance, today)
        await add_rows(session, user.id, account, rows)
    await share_a_meal(session, user.id)
    await rate_purchases(session, user.id)
    await return_something(session, user.id, today)
    session.add(
        Profile(
            user_id=user.id,
            pay_cents=PAY_CENTS,
            pay_frequency=PayFrequency.BIWEEKLY,
            next_pay_date=demo.next_pay_date,
            cushion_cents=150_000,
            work_status=WorkStatus.FULL_TIME,
        )
    )
    for details in (
        AccountDetails("TFSA", AccountKind.TFSA, 2_100_000, is_spendable=False),
        AccountDetails("Savings", AccountKind.SAVINGS, 270_000, is_spendable=False),
    ):
        await save_account(session, user.id, details, today)
    savings = await find_or_create_account(session, user.id, "Savings", AccountKind.SAVINGS)
    await add_rows(session, user.id, savings, moved_in)
    tfsa = await find_or_create_account(session, user.id, "TFSA", AccountKind.TFSA)
    for months, cents in enumerate(TFSA_BEFORE, start=1):
        await record_balance(session, tfsa, cents, add_months(today, -months))
    await save_holdings(
        session,
        user.id,
        "TFSA",
        AccountKind.TFSA,
        [
            HoldingDetails("XEQT", "iShares Core Equity ETF", Decimal(310), 1_162_500, 948_600),
            HoldingDetails("VFV", "Vanguard S&P 500 Index ETF", Decimal(28), 448_000, 361_200),
            HoldingDetails("SHOP", "Shopify Inc.", Decimal(12), 187_200, 204_000),
            HoldingDetails("CASH", "Cash", None, 302_300, None),
        ],
        today,
    )
    for holding in await session.scalars(select(Holding).where(Holding.user_id == user.id)):
        holding.day_change_cents = DAY_CHANGES.get(holding.symbol)
        holding.day_change_on = today if holding.symbol in DAY_CHANGES else None
    for name, price_cents, days_ago, decision in WISHES:
        added_on = today - timedelta(days=days_ago)
        session.add(
            Wish(
                user_id=user.id,
                name=name,
                price_cents=price_cents,
                added_on=added_on,
                ready_on=ready_on(price_cents, added_on),
                decision=decision,
                decided_on=today if decision else None,
            )
        )
    session.add(
        ScheduledPayment(
            user_id=user.id,
            name="Life insurance",
            amount_cents=50_000,
            frequency=PaymentFrequency.YEARLY,
            first_date=add_months(today, 4),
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
    """Old demos go with everything in them. Old sessions and limits go too."""
    await session.execute(delete(User).where(User.is_demo, User.expires_at < now))
    oldest = now - timedelta(days=session_days)
    await session.execute(delete(AccessToken).where(AccessToken.__table__.c.created_at < oldest))
    await session.execute(delete(RateLimitCount).where(RateLimitCount.resets_at < now))
    await session.commit()
