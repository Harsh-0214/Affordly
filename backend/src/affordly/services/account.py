"""Everything a person can do with their whole account: take it with them, or erase it."""

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from affordly.domain.export import plain_amount, safe_cell, to_csv
from affordly.models import (
    AccessToken,
    Account,
    AwaitedRefund,
    BalanceRecord,
    Base,
    BudgetTarget,
    ChallengeRow,
    CustomCategory,
    Holding,
    MerchantOpinion,
    MerchantRule,
    Profile,
    SavedHousePlan,
    SavingsGoal,
    ScheduledPayment,
    TextRuleRow,
    Transaction,
    TransactionPart,
    User,
    Wish,
)
from affordly.services.categories import list_own

EXPORTED: dict[str, type[Base]] = {
    "profile": Profile,
    "accounts": Account,
    "transactions": Transaction,
    "split_purchases": TransactionPart,
    "refunds": AwaitedRefund,
    "investments": Holding,
    "balance_history": BalanceRecord,
    "merchant_choices": MerchantRule,
    "text_rules": TextRuleRow,
    "own_categories": CustomCategory,
    "worth_it_choices": MerchantOpinion,
    "budget_targets": BudgetTarget,
    "goals": SavingsGoal,
    "slept_on": Wish,
    "challenges": ChallengeRow,
    "scheduled_payments": ScheduledPayment,
    "house_plan": SavedHousePlan,
}
INTERNAL_COLUMNS = {
    "user_id",
    "fingerprint",
    "change_id",
    "before_category",
    "before_source",
}


def _plain(value: object) -> object:
    if isinstance(value, date | datetime):
        return value.isoformat()
    return str(value) if isinstance(value, uuid.UUID | Decimal) else value


async def export_everything(session: AsyncSession, user: User) -> dict[str, Any]:
    exported: dict[str, Any] = {
        "account": {
            "email": user.email,
            "time_zone": user.time_zone,
            "ai_enabled": user.ai_enabled,
            "created_at": user.created_at.isoformat(),
        }
    }
    for name, model in EXPORTED.items():
        columns = [c for c in model.__table__.columns if c.name not in INTERNAL_COLUMNS]
        rows = await session.execute(
            select(*columns).where(model.__table__.c.user_id == user.id).order_by(*columns[:1])
        )
        exported[name] = [
            {column: _plain(value) for column, value in row._mapping.items()} for row in rows
        ]
    return exported


async def export_transactions(session: AsyncSession, user_id: uuid.UUID) -> str:
    """A split purchase has a line for each part, so a spreadsheet adds up like the app does."""
    own_names = {own.key: safe_cell(own.name) for own in await list_own(session, user_id)}
    rows = await session.execute(
        select(
            Transaction.posted_on,
            Account.name,
            Transaction.description,
            func.coalesce(TransactionPart.amount_cents, Transaction.amount_cents),
            func.coalesce(TransactionPart.category, Transaction.category),
            TransactionPart.owed_by,
        )
        .outerjoin(TransactionPart, TransactionPart.transaction_id == Transaction.id)
        .join(Account, Account.id == Transaction.account_id)
        .where(Transaction.user_id == user_id, Account.user_id == user_id)
        .order_by(Transaction.posted_on, Transaction.id, TransactionPart.place)
    )
    return to_csv(
        ["Date", "Account", "Description", "Amount", "Category"],
        [
            [
                day.isoformat(),
                safe_cell(account),
                safe_cell(f"{description} (owed by {owed_by})" if owed_by else description),
                plain_amount(cents),
                own_names.get(category, category),
            ]
            for day, account, description, cents, category, owed_by in rows
        ],
    )


async def end_all_sessions(session: AsyncSession, user_id: uuid.UUID) -> None:
    await session.execute(delete(AccessToken).where(AccessToken.__table__.c.user_id == user_id))


async def delete_account(session: AsyncSession, user_id: uuid.UUID) -> None:
    """Every table that holds personal data cascades from this row."""
    await session.execute(delete(User).where(User.__table__.c.id == user_id))
