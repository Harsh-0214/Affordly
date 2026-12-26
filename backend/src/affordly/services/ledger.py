"""Database access for accounts and transactions. Every query is limited to one user."""

import uuid
from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date

from sqlalchemy import ColumnElement, delete, func, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from affordly.domain.accounts import AccountKind
from affordly.domain.categories import Category, CategorySource
from affordly.domain.categorize import categorize, merchant_key
from affordly.domain.ledger import Entry
from affordly.domain.periods import Month
from affordly.domain.statements import StatementRow, fingerprints
from affordly.errors import AppError, not_found
from affordly.models import Account, MerchantRule, Transaction

MAX_TRANSACTIONS_PER_USER = 100_000
MAX_ACCOUNTS_PER_USER = 20
INSERT_BATCH = 1_000


@dataclass(frozen=True)
class ImportResult:
    added: int
    duplicates: int
    unsorted: int


@dataclass(frozen=True)
class TransactionPage:
    items: Sequence[Transaction]
    total: int
    out_cents: int
    in_cents: int


async def load_entries(session: AsyncSession, user_id: uuid.UUID) -> list[Entry]:
    rows = await session.execute(
        select(
            Transaction.account_id,
            Transaction.posted_on,
            Transaction.merchant_key,
            Transaction.amount_cents,
            Transaction.category,
        ).where(Transaction.user_id == user_id)
    )
    return [
        Entry(str(account), day, merchant, amount, category)
        for account, day, merchant, amount, category in rows
    ]


async def list_accounts(session: AsyncSession, user_id: uuid.UUID) -> Sequence[Account]:
    found = await session.scalars(
        select(Account).where(Account.user_id == user_id).order_by(Account.name)
    )
    return found.all()


def check_room_for_account(existing: Sequence[Account]) -> None:
    if len(existing) >= MAX_ACCOUNTS_PER_USER:
        raise AppError(422, "too_many_accounts", "You have reached the limit of 20 accounts.")


async def find_or_create_account(
    session: AsyncSession, user_id: uuid.UUID, name: str, kind: AccountKind
) -> Account:
    accounts = await list_accounts(session, user_id)
    for account in accounts:
        if account.name.lower() == name.lower():
            return account
    check_room_for_account(accounts)
    # Two imports can create the same account at once. The second one uses the first one's.
    await session.execute(
        insert(Account)
        .values(
            id=uuid.uuid4(),
            user_id=user_id,
            name=name,
            kind=kind,
            is_spendable=kind is AccountKind.CHEQUING,
        )
        .on_conflict_do_nothing(index_elements=["user_id", "name"])
    )
    created = await session.scalars(
        select(Account).where(Account.user_id == user_id, Account.name == name)
    )
    return created.one()


async def days_by_account(session: AsyncSession, user_id: uuid.UUID) -> dict[uuid.UUID, list[date]]:
    rows = await session.execute(
        select(Transaction.account_id, Transaction.posted_on).where(Transaction.user_id == user_id)
    )
    days: dict[uuid.UUID, list[date]] = defaultdict(list)
    for account_id, day in rows:
        days[account_id].append(day)
    return days


async def remove_account(session: AsyncSession, user_id: uuid.UUID, account_id: uuid.UUID) -> None:
    """Its transactions go with it, through the foreign key."""
    removed = await session.scalars(
        delete(Account)
        .where(Account.id == account_id, Account.user_id == user_id)
        .returning(Account.id)
    )
    if removed.one_or_none() is None:
        raise not_found("account")


async def remembered_categories(
    session: AsyncSession, user_id: uuid.UUID
) -> dict[str, tuple[str, CategorySource]]:
    rules = await session.scalars(select(MerchantRule).where(MerchantRule.user_id == user_id))
    return {r.merchant_key: (r.category, CategorySource(r.source)) for r in rules}


async def add_rows(
    session: AsyncSession, user_id: uuid.UUID, account: Account, rows: Sequence[StatementRow]
) -> ImportResult:
    """Insert new rows and skip any already imported. The database enforces the uniqueness."""
    existing = await session.scalar(
        select(func.count()).select_from(Transaction).where(Transaction.user_id == user_id)
    )
    if (existing or 0) + len(rows) > MAX_TRANSACTIONS_PER_USER:
        raise AppError(422, "too_many_transactions", "That would go over the storage limit.")

    remembered = await remembered_categories(session, user_id)
    is_card = account.kind == AccountKind.CREDIT_CARD
    values = []
    for row, fingerprint in zip(rows, fingerprints(str(account.id), rows), strict=True):
        category, source = categorize(
            row.description, row.amount_cents, remembered, is_card=is_card
        )
        values.append(
            {
                "id": uuid.uuid4(),
                "user_id": user_id,
                "account_id": account.id,
                "posted_on": row.posted_on,
                "description": row.description,
                "merchant_key": merchant_key(row.description),
                "amount_cents": row.amount_cents,
                "category": category,
                "category_source": source,
                "fingerprint": fingerprint,
            }
        )

    added: list[str] = []
    for start in range(0, len(values), INSERT_BATCH):
        inserted = await session.scalars(
            insert(Transaction)
            .values(values[start : start + INSERT_BATCH])
            .on_conflict_do_nothing(index_elements=["account_id", "fingerprint"])
            .returning(Transaction.category)
        )
        added.extend(inserted)
    return ImportResult(
        added=len(added),
        duplicates=len(rows) - len(added),
        unsorted=added.count(Category.UNCATEGORIZED),
    )


async def list_transactions(
    session: AsyncSession,
    user_id: uuid.UUID,
    *,
    month: Month | None = None,
    category: str | None = None,
    account_id: uuid.UUID | None = None,
    search: str | None = None,
    limit: int = 50,
    offset: int = 0,
) -> TransactionPage:
    conditions: list[ColumnElement[bool]] = [Transaction.user_id == user_id]
    if month:
        conditions.append(Transaction.posted_on.between(month.first, month.last))
    if category:
        conditions.append(Transaction.category == category)
    if account_id:
        conditions.append(Transaction.account_id == account_id)
    if search:
        conditions.append(Transaction.description.icontains(search, autoescape=True))
    amount = Transaction.amount_cents
    summed = await session.execute(
        select(
            func.count(),
            func.coalesce(func.sum(amount).filter(amount < 0), 0),
            func.coalesce(func.sum(amount).filter(amount > 0), 0),
        ).where(*conditions)
    )
    total, out, into = summed.one()
    items = await session.scalars(
        select(Transaction)
        .where(*conditions)
        .order_by(Transaction.posted_on.desc(), Transaction.id)
        .limit(limit)
        .offset(offset)
    )
    return TransactionPage(items.all(), total, -int(out), int(into))


async def set_category(
    session: AsyncSession, user_id: uuid.UUID, transaction_id: uuid.UUID, category: str
) -> int:
    """Change the category for a merchant everywhere, and remember it for later imports."""
    merchant = await session.scalar(
        select(Transaction.merchant_key).where(
            Transaction.id == transaction_id, Transaction.user_id == user_id
        )
    )
    if merchant is None:
        raise not_found("transaction")
    return await apply_rule(session, user_id, merchant, category, CategorySource.USER)


async def apply_rule(
    session: AsyncSession,
    user_id: uuid.UUID,
    merchant: str,
    category: str,
    source: CategorySource,
) -> int:
    rule = insert(MerchantRule).values(
        user_id=user_id, merchant_key=merchant, category=category, source=source
    )
    await session.execute(
        rule.on_conflict_do_update(
            index_elements=["user_id", "merchant_key"],
            set_={"category": category, "source": source},
        )
    )
    changed = await session.scalars(
        update(Transaction)
        .where(Transaction.user_id == user_id, Transaction.merchant_key == merchant)
        .values(category=category, category_source=source)
        .returning(Transaction.id)
    )
    return len(changed.all())


async def newest_date(session: AsyncSession, user_id: uuid.UUID) -> date | None:
    return await session.scalar(
        select(func.max(Transaction.posted_on)).where(Transaction.user_id == user_id)
    )
