import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from fastapi_users_db_sqlalchemy import SQLAlchemyBaseUserTableUUID
from fastapi_users_db_sqlalchemy.access_token import SQLAlchemyBaseAccessTokenTableUUID
from sqlalchemy import (
    JSON,
    BigInteger,
    DateTime,
    ForeignKey,
    Index,
    MetaData,
    Numeric,
    String,
    UniqueConstraint,
    false,
    func,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from affordly.domain.accounts import AccountKind
from affordly.domain.categories import CategorySource
from affordly.domain.challenges import ChallengeKind
from affordly.domain.house import Province
from affordly.domain.ledger import Rating
from affordly.domain.payments import PaymentFrequency
from affordly.domain.periods import PayFrequency
from affordly.domain.wishes import Decision
from affordly.domain.worth import Opinion


class Base(DeclarativeBase):
    metadata = MetaData(
        naming_convention={
            "ix": "ix_%(table_name)s_%(column_0_N_name)s",
            "uq": "uq_%(table_name)s_%(column_0_N_name)s",
            "fk": "fk_%(table_name)s_%(column_0_name)s",
            "pk": "pk_%(table_name)s",
        }
    )


def owner(*, primary_key: bool = False) -> Mapped[uuid.UUID]:
    return mapped_column(ForeignKey("user.id", ondelete="CASCADE"), primary_key=primary_key)


def new_id() -> Mapped[uuid.UUID]:
    return mapped_column(primary_key=True, default=uuid.uuid4)


def cents(*, nullable: bool = False) -> Mapped[int]:
    return mapped_column(BigInteger, nullable=nullable)


class User(SQLAlchemyBaseUserTableUUID, Base):
    is_demo: Mapped[bool] = mapped_column(default=False)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)
    time_zone: Mapped[str] = mapped_column(String(64), default="America/Toronto")
    ai_enabled: Mapped[bool] = mapped_column(default=False)
    overview_layout: Mapped[list[str] | None] = mapped_column(JSON)
    """The parts of the overview this person wants, in order. None means the usual ones."""
    app_colour: Mapped[str | None] = mapped_column(String(7))
    """A hex colour such as #0066ff. None means the usual green."""
    sorted_version: Mapped[int] = mapped_column(default=0, server_default="0")
    """The version of the sorter that last went over this person's transactions."""
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class AccessToken(SQLAlchemyBaseAccessTokenTableUUID, Base):
    __tablename__ = "access_token"

    if not TYPE_CHECKING:
        token: Mapped[str] = mapped_column(String(64), primary_key=True)


class Profile(Base):
    __tablename__ = "profile"

    user_id: Mapped[uuid.UUID] = owner(primary_key=True)
    pay_cents: Mapped[int | None] = mapped_column(BigInteger)
    pay_frequency: Mapped[PayFrequency | None] = mapped_column(String(16))
    next_pay_date: Mapped[date | None]
    cash_cents: Mapped[int | None] = mapped_column(BigInteger)
    cash_updated_on: Mapped[date | None]
    cushion_cents: Mapped[int | None] = mapped_column(BigInteger)
    work_status: Mapped[str | None] = mapped_column(String(16))
    work_status_on: Mapped[date | None]
    """The day the status last changed. None if that was before we kept track."""
    declined_pay_cents: Mapped[int | None] = mapped_column(BigInteger)
    """The pay we found and the person said no to, so we do not keep asking."""
    declined_pay_from: Mapped[str | None] = mapped_column(String(60))
    """Who paid it. Empty if the bank gave no name. None covers everyone, from before we kept it."""


class BudgetTarget(Base):
    __tablename__ = "budget_target"

    user_id: Mapped[uuid.UUID] = owner(primary_key=True)
    category: Mapped[str] = mapped_column(String(24), primary_key=True)
    target_cents: Mapped[int] = cents()


class Account(Base):
    __tablename__ = "account"
    __table_args__ = (UniqueConstraint("user_id", "name"),)

    id: Mapped[uuid.UUID] = new_id()
    user_id: Mapped[uuid.UUID] = owner()
    name: Mapped[str] = mapped_column(String(60))
    kind: Mapped[AccountKind] = mapped_column(String(16))
    balance_cents: Mapped[int | None] = mapped_column(BigInteger)
    balance_updated_on: Mapped[date | None]
    is_spendable: Mapped[bool] = mapped_column(default=False)


class Transaction(Base):
    __tablename__ = "transaction"
    __table_args__ = (
        UniqueConstraint("account_id", "fingerprint"),
        Index(None, "user_id", "posted_on"),
        Index(None, "user_id", "merchant_key"),
    )

    id: Mapped[uuid.UUID] = new_id()
    user_id: Mapped[uuid.UUID] = owner()
    account_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("account.id", ondelete="CASCADE"))
    posted_on: Mapped[date]
    description: Mapped[str] = mapped_column(String(200))
    merchant_key: Mapped[str] = mapped_column(String(80))
    amount_cents: Mapped[int] = cents()
    category: Mapped[str] = mapped_column(String(24))
    category_source: Mapped[CategorySource] = mapped_column(String(8))
    fingerprint: Mapped[str] = mapped_column(String(64))
    is_manual: Mapped[bool] = mapped_column(default=False)
    change_id: Mapped[uuid.UUID | None] = mapped_column(index=True)
    """The last change to many rows at once that this row was part of, so it can be undone."""
    before_category: Mapped[str | None] = mapped_column(String(24))
    before_source: Mapped[CategorySource | None] = mapped_column(String(8))
    verdict: Mapped[Rating | None] = mapped_column(String(8))
    """What the person said about this very purchase. None follows what they think of the shop."""


class AwaitedRefund(Base):
    """Something the person returned. The money is on its way until there is a day it came back."""

    __tablename__ = "awaited_refund"
    __table_args__ = (Index(None, "user_id"),)

    transaction_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("transaction.id", ondelete="CASCADE"), primary_key=True
    )
    user_id: Mapped[uuid.UUID] = owner()
    amount_cents: Mapped[int] = cents()
    asked_on: Mapped[date]
    refunded_on: Mapped[date | None]


class Wish(Base):
    """Something the person wants, and sleeps on first."""

    __tablename__ = "wish"
    __table_args__ = (Index(None, "user_id"),)

    id: Mapped[uuid.UUID] = new_id()
    user_id: Mapped[uuid.UUID] = owner()
    name: Mapped[str] = mapped_column(String(60))
    price_cents: Mapped[int] = cents()
    added_on: Mapped[date]
    ready_on: Mapped[date]
    decision: Mapped[Decision | None] = mapped_column(String(8))
    decided_on: Mapped[date | None]


class TransactionPart(Base):
    """A share of one purchase. A purchase has either none of these, or ones that add up to it."""

    __tablename__ = "transaction_part"
    __table_args__ = (Index(None, "user_id"), Index(None, "transaction_id"))

    id: Mapped[uuid.UUID] = new_id()
    user_id: Mapped[uuid.UUID] = owner()
    transaction_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("transaction.id", ondelete="CASCADE")
    )
    place: Mapped[int]
    amount_cents: Mapped[int] = cents()
    """Below zero, like the purchase it is a part of."""
    category: Mapped[str] = mapped_column(String(24))
    """Always transfers when a friend owes it, since that money is not the person's spending."""
    owed_by: Mapped[str | None] = mapped_column(String(60))
    paid_back_on: Mapped[date | None]


class BalanceRecord(Base):
    """What an account held, or what was owed, at the end of a day somebody told us about."""

    __tablename__ = "balance_record"
    __table_args__ = (Index(None, "user_id"),)

    account_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("account.id", ondelete="CASCADE"), primary_key=True
    )
    as_of: Mapped[date] = mapped_column(primary_key=True)
    user_id: Mapped[uuid.UUID] = owner()
    cents: Mapped[int] = cents()


class Holding(Base):
    """A stock, fund or cash inside an investment account."""

    __tablename__ = "holding"
    __table_args__ = (UniqueConstraint("account_id", "symbol"), Index(None, "user_id"))

    id: Mapped[uuid.UUID] = new_id()
    user_id: Mapped[uuid.UUID] = owner()
    account_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("account.id", ondelete="CASCADE"))
    symbol: Mapped[str] = mapped_column(String(16))
    name: Mapped[str] = mapped_column(String(60))
    quantity: Mapped[Decimal | None] = mapped_column(Numeric(20, 8))
    value_cents: Mapped[int] = cents()
    cost_cents: Mapped[int | None] = mapped_column(BigInteger)
    priced_on: Mapped[date | None]
    """The day it was worth that much."""
    listing: Mapped[str | None] = mapped_column(String(24))
    """Whose price it follows, such as XEQT.TO. Empty when we looked and nothing fits."""
    checked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    day_change_cents: Mapped[int | None] = mapped_column(BigInteger)
    day_change_on: Mapped[date | None]
    """The last trading day, and how much it moved the value."""


class MerchantRule(Base):
    __tablename__ = "merchant_rule"

    user_id: Mapped[uuid.UUID] = owner(primary_key=True)
    merchant_key: Mapped[str] = mapped_column(String(80), primary_key=True)
    is_money_in: Mapped[bool] = mapped_column(
        primary_key=True, default=False, server_default=false()
    )
    """An answer for deposits only. The other one is for purchases, and for refunds as well."""
    category: Mapped[str] = mapped_column(String(24))
    source: Mapped[CategorySource] = mapped_column(String(8))
    change_id: Mapped[uuid.UUID | None]
    """Set when this answer came with a change to many rows, so undoing that removes it."""


class TextRuleRow(Base):
    """The person's own rule: anything whose description has this text gets this category."""

    __tablename__ = "text_rule"
    __table_args__ = (UniqueConstraint("user_id", "text"),)

    id: Mapped[uuid.UUID] = new_id()
    user_id: Mapped[uuid.UUID] = owner()
    text: Mapped[str] = mapped_column(String(60))
    except_text: Mapped[str | None] = mapped_column(String(60))
    category: Mapped[str] = mapped_column(String(24))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class CustomCategory(Base):
    __tablename__ = "custom_category"
    __table_args__ = (UniqueConstraint("user_id", "name"),)

    key: Mapped[str] = mapped_column(String(24), primary_key=True)
    user_id: Mapped[uuid.UUID] = owner()
    name: Mapped[str] = mapped_column(String(60))
    is_need: Mapped[bool]


class MerchantOpinion(Base):
    """Whether a person thinks a shop is worth it, and what it cost a month when they decided."""

    __tablename__ = "merchant_opinion"

    user_id: Mapped[uuid.UUID] = owner(primary_key=True)
    merchant_key: Mapped[str] = mapped_column(String(80), primary_key=True)
    opinion: Mapped[Opinion] = mapped_column(String(8))
    decided_on: Mapped[date]
    before_cents: Mapped[int] = cents()


class SavingsGoal(Base):
    __tablename__ = "goal"
    __table_args__ = (Index(None, "user_id"),)

    id: Mapped[uuid.UUID] = new_id()
    user_id: Mapped[uuid.UUID] = owner()
    name: Mapped[str] = mapped_column(String(60))
    target_cents: Mapped[int] = cents()
    saved_cents: Mapped[int] = cents()
    monthly_cents: Mapped[int] = cents()
    deadline: Mapped[date | None]
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class ChallengeRow(Base):
    """A small savings challenge someone took on. How it goes is worked out from the statements."""

    __tablename__ = "challenge"
    __table_args__ = (Index(None, "user_id"),)

    id: Mapped[uuid.UUID] = new_id()
    user_id: Mapped[uuid.UUID] = owner()
    kind: Mapped[ChallengeKind] = mapped_column(String(8))
    category: Mapped[str | None] = mapped_column(String(24))
    starts_on: Mapped[date]
    ends_on: Mapped[date]
    target_cents: Mapped[int] = cents()
    target_days: Mapped[int]
    usual_cents: Mapped[int] = cents()
    is_settled: Mapped[bool] = mapped_column(default=False)
    """The person has seen that they won, and decided where the money goes."""


class ScheduledPayment(Base):
    __tablename__ = "scheduled_payment"
    __table_args__ = (Index(None, "user_id"),)

    id: Mapped[uuid.UUID] = new_id()
    user_id: Mapped[uuid.UUID] = owner()
    name: Mapped[str] = mapped_column(String(60))
    amount_cents: Mapped[int] = cents()
    frequency: Mapped[PaymentFrequency] = mapped_column(String(16))
    first_date: Mapped[date]


class SavedHousePlan(Base):
    __tablename__ = "house_plan"

    user_id: Mapped[uuid.UUID] = owner(primary_key=True)
    price_cents: Mapped[int] = cents()
    province: Mapped[Province] = mapped_column(String(2))
    saved_cents: Mapped[int] = cents()
    monthly_cents: Mapped[int] = cents()
    down_payment_cents: Mapped[int | None] = mapped_column(BigInteger)
    gross_income_cents: Mapped[int] = cents()
    debt_cents: Mapped[int] = cents()
    rate_bps: Mapped[int]
    amortization_years: Mapped[int]
    first_home_or_new: Mapped[bool]
    property_tax_cents: Mapped[int | None] = mapped_column(BigInteger)
    heating_cents: Mapped[int | None] = mapped_column(BigInteger)
    condo_fee_cents: Mapped[int] = cents()


class RateLimitCount(Base):
    """Belongs to no one: the key is a digest, so no email or address is stored."""

    __tablename__ = "rate_limit_count"

    key_digest: Mapped[str] = mapped_column(String(64), primary_key=True)
    hits: Mapped[int]
    resets_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
