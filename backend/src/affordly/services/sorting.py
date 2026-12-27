"""Keeps every category up to date. Anything that changes what we know calls `resort`."""

import uuid
from collections import defaultdict

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from affordly.domain.accounts import AccountKind
from affordly.domain.categories import Category, CategorySource
from affordly.domain.sorting import SORTER_VERSION, decide
from affordly.domain.sorting_types import Row
from affordly.domain.text_rules import TextRule
from affordly.models import Account, MerchantRule, TextRuleRow, Transaction, User

BATCH = 1_000


async def lock_sorting(session: AsyncSession, user_id: uuid.UUID) -> None:
    """One change at a time for each person. Call it before writing any row, or two can deadlock."""
    key = func.hashtextextended(f"sorting:{user_id}", 0)
    await session.execute(select(func.pg_advisory_xact_lock(key)))


async def load_rows(session: AsyncSession, user_id: uuid.UUID) -> dict[str, tuple[Row, str, str]]:
    """Every row by ID, each with its category and where that came from."""
    found = await session.execute(
        select(
            Transaction.id,
            Transaction.account_id,
            Account.kind,
            Transaction.posted_on,
            Transaction.description,
            Transaction.merchant_key,
            Transaction.amount_cents,
            Transaction.category,
            Transaction.category_source,
        )
        .join(Account, Account.id == Transaction.account_id)
        .where(Transaction.user_id == user_id)
    )
    return {
        str(item[0]): (
            Row(str(item[0]), str(item[1]), AccountKind(item[2]), *item[3:7]),
            item[7],
            item[8],
        )
        for item in found
    }


async def load_texts(session: AsyncSession, user_id: uuid.UUID) -> list[TextRule]:
    rules = await session.scalars(
        select(TextRuleRow)
        .where(TextRuleRow.user_id == user_id)
        .order_by(TextRuleRow.created_at.desc(), TextRuleRow.id)
    )
    return [TextRule(rule.text, rule.category, rule.except_text) for rule in rules]


def is_old_ai_fee(rule: MerchantRule) -> bool:
    """The AI could once answer "fees", and did so for card payments. Those answers are ignored."""
    return rule.source == CategorySource.AI and rule.category == Category.FEES


async def resort(session: AsyncSession, user_id: uuid.UUID) -> int:
    """Decide every category again, and return how many changed. Hold the lock first.

    Rows are updated behind the back of any loaded `Transaction`, so refresh one before using it.
    """
    await session.flush()
    rows = await load_rows(session, user_id)
    shops: dict[str, str] = {}
    ai_shops: dict[str, str] = {}
    deposits: dict[str, str] = {}
    for rule in await session.scalars(select(MerchantRule).where(MerchantRule.user_id == user_id)):
        if is_old_ai_fee(rule):
            continue
        if rule.is_money_in:
            deposits[rule.merchant_key] = rule.category
        elif rule.source == CategorySource.AI:
            ai_shops[rule.merchant_key] = rule.category
        else:
            shops[rule.merchant_key] = rule.category
    decisions = decide(
        [row for row, _, _ in rows.values()],
        {key for key, (_, _, source) in rows.items() if source == CategorySource.HAND},
        shops,
        ai_shops,
        await load_texts(session, user_id),
        deposits,
    )
    groups: dict[tuple[str, CategorySource], list[uuid.UUID]] = defaultdict(list)
    changed = 0
    for key, (category, source) in decisions.items():
        _, old_category, old_source = rows[key]
        if (category, source) != (old_category, old_source):
            groups[category, source].append(uuid.UUID(key))
            changed += category != old_category
    for (category, source), ids in groups.items():
        for start in range(0, len(ids), BATCH):
            await session.execute(
                update(Transaction)
                .where(Transaction.id.in_(ids[start : start + BATCH]))
                .values(category=category, category_source=source)
                .execution_options(synchronize_session=False)
            )
    return changed


async def catch_up(session: AsyncSession, user: User) -> None:
    """Sort everything once more when the sorter got better since this person was last here."""
    if user.sorted_version >= SORTER_VERSION:
        return
    await lock_sorting(session, user.id)
    await resort(session, user.id)
    user.sorted_version = SORTER_VERSION
    session.add(user)
    await session.commit()
