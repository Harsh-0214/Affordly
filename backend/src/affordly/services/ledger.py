"""Database access for accounts and transactions. Every query is limited to one user."""

import uuid
from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Literal

from sqlalchemy import ColumnElement, and_, delete, exists, func, or_, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from affordly.domain.accounts import AccountKind
from affordly.domain.categories import NOT_SPENDING, Category, CategorySource, is_about_deposits
from affordly.domain.categorize import merchant_key
from affordly.domain.hints import Bought, SharedWord, shared_words, suggest_category
from affordly.domain.ledger import Entry
from affordly.domain.periods import Month
from affordly.domain.sides import Side
from affordly.domain.statements import StatementRow, fingerprints
from affordly.errors import AppError, not_found
from affordly.models import (
    Account,
    AwaitedRefund,
    MerchantRule,
    TextRuleRow,
    Transaction,
    TransactionPart,
)
from affordly.services.sides import on_side
from affordly.services.sorting import lock_sorting, resort
from affordly.services.splits import is_split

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


async def load_entries(
    session: AsyncSession, user_id: uuid.UUID, account_id: uuid.UUID | None = None
) -> list[Entry]:
    """A purchase that was split has an entry for each part, so every total agrees."""
    wanted = [Transaction.user_id == user_id]
    if account_id:
        wanted.append(Transaction.account_id == account_id)
    rows = await session.execute(
        select(
            Transaction.account_id,
            Transaction.posted_on,
            Transaction.merchant_key,
            func.coalesce(TransactionPart.amount_cents, Transaction.amount_cents),
            func.coalesce(TransactionPart.category, Transaction.category),
            TransactionPart.transaction_id,
            Transaction.verdict,
        )
        .outerjoin(TransactionPart, TransactionPart.transaction_id == Transaction.id)
        .where(*wanted)
    )
    return [
        Entry(str(account), day, merchant, amount, category, str(split) if split else None, verdict)
        for account, day, merchant, amount, category, split, verdict in rows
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


async def remove_account(session: AsyncSession, user_id: uuid.UUID, account_id: uuid.UUID) -> None:
    """Its transactions go with it, through the foreign key."""
    await lock_sorting(session, user_id)
    removed = await session.scalars(
        delete(Account)
        .where(Account.id == account_id, Account.user_id == user_id)
        .returning(Account.id)
    )
    if removed.one_or_none() is None:
        raise not_found("account")
    await resort(session, user_id)


async def add_rows(
    session: AsyncSession, user_id: uuid.UUID, account: Account, rows: Sequence[StatementRow]
) -> ImportResult:
    """Insert new rows and skip any already imported. The database enforces the uniqueness."""
    await lock_sorting(session, user_id)
    existing = await session.scalar(
        select(func.count()).select_from(Transaction).where(Transaction.user_id == user_id)
    )
    if (existing or 0) + len(rows) > MAX_TRANSACTIONS_PER_USER:
        raise AppError(422, "too_many_transactions", "That would go over the storage limit.")

    values = [
        {
            "id": uuid.uuid4(),
            "user_id": user_id,
            "account_id": account.id,
            "posted_on": row.posted_on,
            "description": row.description,
            "merchant_key": merchant_key(row.description),
            "amount_cents": row.amount_cents,
            "category": Category.UNCATEGORIZED,
            "category_source": CategorySource.NONE,
            "fingerprint": fingerprint,
            "is_manual": False,
        }
        for row, fingerprint in zip(rows, fingerprints(str(account.id), rows), strict=True)
    ]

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
    await resort(session, user_id)
    unsorted = 0
    for start in range(0, len(added), INSERT_BATCH):
        unsorted += (
            await session.scalar(
                select(func.count())
                .select_from(Transaction)
                .where(
                    Transaction.id.in_([row.id for row in added[start : start + INSERT_BATCH]]),
                    Transaction.category == Category.UNCATEGORIZED,
                )
            )
            or 0
        )
    return ImportResult(
        added=len(added),
        duplicates=len(rows) - len(added),
        unsorted=unsorted,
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
        if entry.category_source in (CategorySource.USER, CategorySource.HAND):
            row.category, row.category_source = entry.category, CategorySource.HAND
        row.verdict = entry.verdict
        for kept in (TransactionPart, AwaitedRefund):
            await session.execute(
                update(kept).where(kept.transaction_id == entry.id).values(transaction_id=row.id)
            )
        await session.delete(entry)
        replaced += 1
    await session.flush()
    return replaced


@dataclass(frozen=True)
class UnsortedShop:
    transaction_id: uuid.UUID
    description: str
    count: int
    out_cents: int
    last_on: date
    suggested: str | None
    """Our guess, for the person to accept with one press."""


async def unsorted_shops(session: AsyncSession, user_id: uuid.UUID) -> list[UnsortedShop]:
    """One row for each shop, so one answer sorts all of its purchases. Biggest first."""
    found = await session.scalars(
        select(Transaction)
        .where(
            Transaction.user_id == user_id,
            Transaction.category == Category.UNCATEGORIZED,
            ~is_split(),
        )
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
            suggested=suggest_category(
                items[0].description,
                [Bought(item.posted_on, item.amount_cents) for item in items],
            ),
        )
        for items in shops.values()
    ]
    return sorted(grouped, key=lambda shop: (-abs(shop.out_cents), shop.description))


async def words_worth_a_rule(
    session: AsyncSession, user_id: uuid.UUID, shops: Sequence[UnsortedShop]
) -> list[SharedWord]:
    rules = await session.scalars(select(TextRuleRow.text).where(TextRuleRow.user_id == user_id))
    return shared_words((shop.description for shop in shops), list(rules))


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
    await lock_sorting(session, user_id)
    account = await session.scalar(
        select(Account).where(Account.id == entry.account_id, Account.user_id == user_id)
    )
    if account is None:
        raise not_found("account")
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
        if (item.amount_cents, item.category) != (entry.amount_cents, entry.category):
            # The parts were for the entry as it was.
            await session.execute(
                delete(TransactionPart).where(TransactionPart.transaction_id == item.id)
            )
    item.account_id = account.id
    item.posted_on = entry.posted_on
    item.description = entry.description
    item.merchant_key = merchant_key(entry.description)
    item.amount_cents = entry.amount_cents
    # Undoing an earlier change to many rows must not touch what was typed since.
    item.change_id = item.before_category = item.before_source = None
    if entry.category is None:
        item.category, item.category_source = Category.UNCATEGORIZED, CategorySource.NONE
    else:
        item.category, item.category_source = entry.category, CategorySource.HAND
    await resort(session, user_id)
    await session.refresh(item)
    return item


async def remove_transaction(
    session: AsyncSession, user_id: uuid.UUID, transaction_id: uuid.UUID
) -> None:
    await lock_sorting(session, user_id)
    removed = await session.scalars(
        delete(Transaction)
        .where(Transaction.id == transaction_id, Transaction.user_id == user_id)
        .returning(Transaction.id)
    )
    if removed.one_or_none() is None:
        raise not_found("transaction")
    await resort(session, user_id)


@dataclass(frozen=True)
class TransactionFilter:
    month: Month | None = None
    category: str | None = None
    account_id: uuid.UUID | None = None
    search: str | None = None
    side: Side | None = None


def matching(user_id: uuid.UUID, wanted: TransactionFilter) -> list[ColumnElement[bool]]:
    """The conditions for one person's transactions that fit a filter."""
    conditions: list[ColumnElement[bool]] = [Transaction.user_id == user_id]
    if wanted.month:
        conditions.append(Transaction.posted_on.between(wanted.month.first, wanted.month.last))
    if wanted.category:
        in_a_part = exists().where(
            TransactionPart.transaction_id == Transaction.id,
            TransactionPart.category == wanted.category,
        )
        conditions.append(
            or_(in_a_part, and_(Transaction.category == wanted.category, ~is_split()))
        )
    if wanted.account_id:
        conditions.append(Transaction.account_id == wanted.account_id)
    if wanted.search:
        conditions.append(Transaction.description.icontains(wanted.search, autoescape=True))
    if wanted.side:
        conditions.append(on_side(wanted.side))
    return conditions


async def list_transactions(
    session: AsyncSession,
    user_id: uuid.UUID,
    wanted: TransactionFilter,
    *,
    limit: int = 50,
    offset: int = 0,
) -> TransactionPage:
    conditions = matching(user_id, wanted)
    amount: ColumnElement[int] = Transaction.amount_cents.expression
    if wanted.category:
        # Of a split purchase, only the part in this category counts here.
        part = (
            select(func.sum(TransactionPart.amount_cents))
            .where(
                TransactionPart.transaction_id == Transaction.id,
                TransactionPart.category == wanted.category,
            )
            .scalar_subquery()
        )
        amount = func.coalesce(part, Transaction.amount_cents)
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


type Scope = Literal["one", "shop"]


@dataclass(frozen=True)
class CategoryChange:
    updated: int
    scope: Scope
    others: int
    """After changing only one: how many more from the same shop could follow."""
    had_rule: bool
    """A text rule had sorted it, and still sorts the rest."""


async def set_category(
    session: AsyncSession,
    user_id: uuid.UUID,
    transaction_id: uuid.UUID,
    category: str,
    scope: Scope | None = None,
) -> CategoryChange:
    """Set one row by hand. The first answer for a shop also counts for the rest of the shop.

    Once the person has decided something about a row, another change is an exception, so it
    stays with that row unless they ask for more.
    """
    await lock_sorting(session, user_id)
    item = await session.scalar(
        select(Transaction).where(Transaction.id == transaction_id, Transaction.user_id == user_id)
    )
    if item is None:
        raise not_found("transaction")
    if await session.scalar(
        select(TransactionPart.id).where(TransactionPart.transaction_id == item.id).limit(1)
    ):
        raise AppError(409, "is_split", "This purchase is split. Change its parts instead.")
    if scope is None:
        decided = {
            CategorySource.TEXT,
            CategorySource.MOVE,
            CategorySource.HAND,
            CategorySource.USER,
        }
        scope = "one" if item.category_source in decided else "shop"
    about_deposits = is_about_deposits(category, item.amount_cents)
    had_rule = item.category_source == CategorySource.TEXT
    updated = int(item.category != category)
    item.category, item.category_source = category, CategorySource.HAND
    item.change_id = item.before_category = item.before_source = None
    await session.flush()
    rest_of_shop = [
        Transaction.user_id == user_id,
        Transaction.merchant_key == item.merchant_key,
        Transaction.id != item.id,
        Transaction.category != category,
    ]
    if about_deposits:
        rest_of_shop.append(Transaction.amount_cents > 0)
    elif item.amount_cents < 0 and await _has_deposit_answer(session, user_id, item.merchant_key):
        rest_of_shop.append(Transaction.amount_cents < 0)
    # Left alone by the person, but never sorted either.
    still_open = and_(
        Transaction.category_source == CategorySource.HAND,
        Transaction.category == Category.UNCATEGORIZED,
    )
    if scope == "shop":
        followed = await session.scalars(
            update(Transaction)
            .where(*rest_of_shop, still_open)
            .values(category=category, change_id=None, before_category=None, before_source=None)
            .returning(Transaction.id)
            .execution_options(synchronize_session=False)
        )
        updated += len(followed.all())
        if item.amount_cents > 0 and not about_deposits:
            # The shop's answer now covers its deposits too, so an older one must not hide it.
            await session.execute(
                delete(MerchantRule).where(
                    MerchantRule.user_id == user_id,
                    MerchantRule.merchant_key == item.merchant_key,
                    MerchantRule.is_money_in,
                )
            )
        await apply_rule(
            session,
            user_id,
            item.merchant_key,
            category,
            CategorySource.USER,
            is_money_in=about_deposits,
        )
    updated += await resort(session, user_id)
    others = 0
    if scope == "one":
        # Rows under a text rule are not counted, since that rule wins over the shop's answer.
        fixed = (CategorySource.HAND, CategorySource.TEXT)
        if category not in NOT_SPENDING:
            # Nor is pay, which an answer about purchases leaves alone.
            rest_of_shop.append(Transaction.category != Category.PAY)
        others = (
            await session.scalar(
                select(func.count())
                .select_from(Transaction)
                .where(*rest_of_shop, or_(Transaction.category_source.not_in(fixed), still_open))
            )
            or 0
        )
    return CategoryChange(updated, scope, others, had_rule)


async def _has_deposit_answer(session: AsyncSession, user_id: uuid.UUID, merchant: str) -> bool:
    found = await session.scalar(
        select(MerchantRule.category).where(
            MerchantRule.user_id == user_id,
            MerchantRule.merchant_key == merchant,
            MerchantRule.is_money_in,
        )
    )
    return found is not None


async def apply_rule(
    session: AsyncSession,
    user_id: uuid.UUID,
    merchant: str,
    category: str,
    source: CategorySource,
    *,
    is_money_in: bool = False,
) -> None:
    """Remember the answer for a shop. Call `resort` after, so its rows follow."""
    rule = insert(MerchantRule).values(
        user_id=user_id,
        merchant_key=merchant,
        is_money_in=is_money_in,
        category=category,
        source=source,
    )
    await session.execute(
        rule.on_conflict_do_update(
            index_elements=["user_id", "merchant_key", "is_money_in"],
            set_={"category": category, "source": source, "change_id": None},
        )
    )


async def newest_date(session: AsyncSession, user_id: uuid.UUID) -> date | None:
    return await session.scalar(
        select(func.max(Transaction.posted_on)).where(Transaction.user_id == user_id)
    )
