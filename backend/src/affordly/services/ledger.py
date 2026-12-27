"""Database access for accounts and transactions. Every query is limited to one user."""

import uuid
from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, timedelta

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
# Banks often post a purchase a few days after it was made.
MANUAL_MATCH = timedelta(days=4)


@dataclass(frozen=True)
class ImportResult:
    added: int
    duplicates: int
    unsorted: int
    replaced: int
    """Entries typed by hand that the statement now covers."""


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
                "is_manual": False,
            }
        )

    added: list[Transaction] = []
    for start in range(0, len(values), INSERT_BATCH):
        inserted = await session.scalars(
            insert(Transaction)
            .values(values[start : start + INSERT_BATCH])
            .on_conflict_do_nothing(index_elements=["account_id", "fingerprint"])
            .returning(Transaction)
        )
        added.extend(inserted)
    replaced = await _replace_manual(session, account.id, added)
    await sort_again(session, user_id)
    return ImportResult(
        added=len(added),
        duplicates=len(rows) - len(added),
        unsorted=sum(item.category == Category.UNCATEGORIZED for item in added),
        replaced=replaced,
    )


async def _replace_manual(
    session: AsyncSession, account_id: uuid.UUID, added: Sequence[Transaction]
) -> int:
    """A purchase typed in by hand gives way to the bank's own row, and passes its category on.

    It has to be the same account and the exact amount, a few days apart at most.
    """
    typed = list(
        await session.scalars(
            select(Transaction).where(Transaction.account_id == account_id, Transaction.is_manual)
        )
    )
    replaced = 0
    taken: set[uuid.UUID] = set()
    for entry in typed:
        matches = [
            row
            for row in added
            if row.id not in taken
            and row.amount_cents == entry.amount_cents
            and abs(row.posted_on - entry.posted_on) <= MANUAL_MATCH
        ]
        if not matches:
            continue
        row = min(matches, key=lambda found: abs(found.posted_on - entry.posted_on))
        taken.add(row.id)
        if entry.category_source == CategorySource.USER:
            row.category, row.category_source = entry.category, entry.category_source
        await session.delete(entry)
        replaced += 1
    await session.flush()
    return replaced


async def sort_again(session: AsyncSession, user_id: uuid.UUID) -> int:
    """Try the unsorted ones once more, now that we may know more shops."""
    unsorted = await session.scalars(
        select(Transaction).where(
            Transaction.user_id == user_id,
            Transaction.category == Category.UNCATEGORIZED,
            Transaction.category_source == CategorySource.NONE,
        )
    )
    remembered = await remembered_categories(session, user_id)
    is_card = {
        account.id: account.kind == AccountKind.CREDIT_CARD
        for account in await list_accounts(session, user_id)
    }
    changed = 0
    for item in unsorted:
        category, source = categorize(
            item.description, item.amount_cents, remembered, is_card=is_card[item.account_id]
        )
        if category != Category.UNCATEGORIZED:
            item.category, item.category_source = category, source
            changed += 1
    await session.flush()
    return changed


@dataclass(frozen=True)
class UnsortedShop:
    transaction_id: uuid.UUID
    description: str
    count: int
    out_cents: int
    last_on: date


async def unsorted_shops(session: AsyncSession, user_id: uuid.UUID) -> list[UnsortedShop]:
    """One row for each shop, so one answer sorts all of its purchases. Biggest first."""
    found = await session.scalars(
        select(Transaction)
        .where(Transaction.user_id == user_id, Transaction.category == Category.UNCATEGORIZED)
        .order_by(Transaction.posted_on.desc(), Transaction.id)
    )
    shops: dict[str, list[Transaction]] = defaultdict(list)
    for item in found:
        shops[item.merchant_key].append(item)
    grouped = [
        UnsortedShop(
            transaction_id=items[0].id,
            description=items[0].description,
            count=len(items),
            out_cents=-sum(item.amount_cents for item in items),
            last_on=items[0].posted_on,
        )
        for items in shops.values()
    ]
    return sorted(grouped, key=lambda shop: (-abs(shop.out_cents), shop.description))


@dataclass(frozen=True)
class ManualEntry:
    account_id: uuid.UUID
    posted_on: date
    description: str
    amount_cents: int
    category: str | None
    """None lets the sorter pick."""


async def save_manual(
    session: AsyncSession,
    user_id: uuid.UUID,
    entry: ManualEntry,
    transaction_id: uuid.UUID | None = None,
) -> Transaction:
    """Add something the person typed, or change it. The bank's own rows cannot be edited."""
    account = await session.scalar(
        select(Account).where(Account.id == entry.account_id, Account.user_id == user_id)
    )
    if account is None:
        raise not_found("account")
    category, source = entry.category, CategorySource.USER
    if category is None:
        category, source = categorize(
            entry.description,
            entry.amount_cents,
            await remembered_categories(session, user_id),
            is_card=account.kind == AccountKind.CREDIT_CARD,
        )
    if transaction_id is None:
        count = await session.scalar(
            select(func.count()).select_from(Transaction).where(Transaction.user_id == user_id)
        )
        if (count or 0) >= MAX_TRANSACTIONS_PER_USER:
            raise AppError(422, "too_many_transactions", "That would go over the storage limit.")
        new_id = uuid.uuid4()
        item = Transaction(
            id=new_id, user_id=user_id, is_manual=True, fingerprint=f"typed-{new_id.hex}"
        )
        session.add(item)
    else:
        found = await session.scalar(
            select(Transaction).where(
                Transaction.id == transaction_id,
                Transaction.user_id == user_id,
                Transaction.is_manual,
            )
        )
        if found is None:
            raise not_found("transaction")
        item = found
    item.account_id = account.id
    item.posted_on = entry.posted_on
    item.description = entry.description
    item.merchant_key = merchant_key(entry.description)
    item.amount_cents = entry.amount_cents
    item.category, item.category_source = category, source
    await session.flush()
    return item


async def remove_transaction(
    session: AsyncSession, user_id: uuid.UUID, transaction_id: uuid.UUID
) -> None:
    removed = await session.scalars(
        delete(Transaction)
        .where(Transaction.id == transaction_id, Transaction.user_id == user_id)
        .returning(Transaction.id)
    )
    if removed.one_or_none() is None:
        raise not_found("transaction")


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
    changed = await apply_rule(session, user_id, merchant, category, CategorySource.USER)
    return changed + await sort_again(session, user_id)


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
