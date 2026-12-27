"""The person's own text rules. `domain.text_rules` decides what they match."""

import uuid
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date

from sqlalchemy import delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from affordly.domain.categories import Category, CategorySource
from affordly.domain.text_rules import TextRule, find_rule, fold
from affordly.errors import AppError, not_found
from affordly.models import TextRuleRow, Transaction
from affordly.services.bulk import check_own_rows
from affordly.services.categories import check_category
from affordly.services.sorting import BATCH, lock_sorting, resort

MAX_RULES = 100
PREVIEW_ROWS = 200


@dataclass(frozen=True)
class SavedRule:
    id: uuid.UUID
    text: str
    except_text: str | None
    category: str
    count: int


@dataclass(frozen=True)
class RuleMatch:
    id: uuid.UUID
    posted_on: date
    description: str
    amount_cents: int
    category: str


@dataclass(frozen=True)
class RulePreview:
    count: int
    out_cents: int
    in_cents: int
    by_hand: int
    """Rows that fit, but that the person set themselves. The rule skips them."""
    rows: Sequence[RuleMatch]


async def _saved(session: AsyncSession, user_id: uuid.UUID) -> list[TextRuleRow]:
    """In the order the sorter uses."""
    found = await session.scalars(
        select(TextRuleRow)
        .where(TextRuleRow.user_id == user_id)
        .order_by(TextRuleRow.created_at.desc(), TextRuleRow.id)
    )
    return list(found)


async def list_rules(session: AsyncSession, user_id: uuid.UUID) -> list[SavedRule]:
    saved = await _saved(session, user_id)
    rules = [TextRule(row.text, row.category, row.except_text) for row in saved]
    counts: Counter[int] = Counter()
    if rules:
        for description in await session.scalars(
            select(Transaction.description).where(
                Transaction.user_id == user_id, Transaction.category_source == CategorySource.TEXT
            )
        ):
            counts[id(find_rule(description, rules))] += 1
    return [
        SavedRule(row.id, row.text, row.except_text, row.category, counts[id(rule)])
        for row, rule in zip(saved, rules, strict=True)
    ]


async def _matches(
    session: AsyncSession, user_id: uuid.UUID, rule: TextRule, rule_id: uuid.UUID | None
) -> tuple[list[RuleMatch], int]:
    """The rows this rule would decide, and how many it skips. A longer rule keeps its own rows."""
    others = await _saved(session, user_id)
    if rule_id is not None and all(row.id != rule_id for row in others):
        raise not_found("rule")
    rules = [
        rule if row.id == rule_id else TextRule(row.text, row.category, row.except_text)
        for row in others
    ]
    if rule_id is None:
        rules.insert(0, rule)
    found = await session.execute(
        select(
            Transaction.id,
            Transaction.posted_on,
            Transaction.description,
            Transaction.amount_cents,
            Transaction.category,
            Transaction.category_source,
        )
        .where(Transaction.user_id == user_id)
        .order_by(Transaction.posted_on.desc(), Transaction.id)
    )
    rows: list[RuleMatch] = []
    by_hand = 0
    for *values, source in found:
        if find_rule(values[2], rules) is not rule:
            continue
        if source == CategorySource.HAND:
            by_hand += 1
        else:
            rows.append(RuleMatch(*values))
    return rows, by_hand


async def preview_rule(
    session: AsyncSession, user_id: uuid.UUID, rule: TextRule, rule_id: uuid.UUID | None = None
) -> RulePreview:
    rows, by_hand = await _matches(session, user_id, rule, rule_id)
    usual = Counter(row.category for row in rows)
    return RulePreview(
        count=len(rows),
        out_cents=-sum(row.amount_cents for row in rows if row.amount_cents < 0),
        in_cents=sum(row.amount_cents for row in rows if row.amount_cents > 0),
        by_hand=by_hand,
        # The odd ones out come first, since those are the ones a person may want to leave alone.
        rows=sorted(rows, key=lambda row: usual[row.category])[:PREVIEW_ROWS],
    )


async def save_rule(
    session: AsyncSession,
    user_id: uuid.UUID,
    rule: TextRule,
    leave_alone: Sequence[uuid.UUID],
    rule_id: uuid.UUID | None = None,
) -> SavedRule:
    """Add a rule, or change the one with the given ID, and sort everything by it."""
    await lock_sorting(session, user_id)
    await check_category(session, user_id, rule.category)
    if rule.category == Category.UNCATEGORIZED:
        raise AppError(422, "pick_a_category", "Pick where these should go.", field="category")
    await check_own_rows(session, user_id, leave_alone)
    existing = await _saved(session, user_id)
    if any(fold(row.text) == rule.wanted and row.id != rule_id for row in existing):
        raise AppError(
            422, "rule_taken", "You already have a rule for that. Change that one.", field="text"
        )
    if rule_id is None and len(existing) >= MAX_RULES:
        raise AppError(422, "too_many_rules", "You have reached the limit of 100 rules.")

    matches, _ = await _matches(session, user_id, rule, rule_id)
    saved_id = rule_id or uuid.uuid4()
    left_alone = set(leave_alone)
    pinned = [row.id for row in matches if row.id in left_alone]
    for start in range(0, len(pinned), BATCH):
        await session.execute(
            update(Transaction)
            .where(Transaction.id.in_(pinned[start : start + BATCH]))
            .values(
                before_category=Transaction.category,
                before_source=Transaction.category_source,
                change_id=saved_id,
                category_source=CategorySource.HAND,
            )
            .execution_options(synchronize_session=False)
        )
    if rule_id is None:
        session.add(
            TextRuleRow(
                id=saved_id,
                user_id=user_id,
                text=rule.text,
                except_text=rule.except_text,
                category=rule.category,
            )
        )
    else:
        row = next(row for row in existing if row.id == rule_id)
        row.text, row.except_text, row.category = rule.text, rule.except_text, rule.category
    await resort(session, user_id)
    return SavedRule(
        saved_id, rule.text, rule.except_text, rule.category, len(matches) - len(pinned)
    )


async def remove_rule(session: AsyncSession, user_id: uuid.UUID, rule_id: uuid.UUID) -> None:
    """Its rows go back to what they would have been without it."""
    await lock_sorting(session, user_id)
    removed = await session.scalar(
        delete(TextRuleRow)
        .where(TextRuleRow.id == rule_id, TextRuleRow.user_id == user_id)
        .returning(TextRuleRow.id)
    )
    if removed is None:
        raise not_found("rule")
    await resort(session, user_id)
