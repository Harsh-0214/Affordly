"""Uses the AI when it is allowed and working, and the built-in wording when it is not."""

import logging
import uuid
from collections.abc import Sequence
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from affordly.ai.assistant import Assistant, AssistantFailed, ExplainRequest, Topic
from affordly.domain.accounts import OWED, AccountKind
from affordly.domain.bank_words import (
    is_card_payment,
    is_fee,
    is_move_wording,
    is_person_to_person,
)
from affordly.domain.categories import Category, CategorySource
from affordly.domain.drafts import DraftRejected, check_choices, check_draft
from affordly.domain.facts import Fact, Segment, to_segments
from affordly.models import Account, MerchantRule, Transaction
from affordly.services.ledger import apply_rule
from affordly.services.sorting import is_old_ai_fee, lock_sorting, resort

logger = logging.getLogger("affordly.ai")

MERCHANTS_PER_REQUEST = 50


@dataclass(frozen=True)
class Wording:
    segments: list[Segment]
    by_ai: bool


async def explain(
    assistant: Assistant, topic: Topic, verdict: str, facts: Sequence[Fact], fallback: str
) -> Wording:
    try:
        draft = await assistant.explain(ExplainRequest(topic, verdict, facts))
        return Wording(check_draft(draft.text, draft.verdict, facts, verdict), by_ai=True)
    except (AssistantFailed, DraftRejected) as exc:
        logger.warning("Used the built-in explanation for %s: %s", topic, exc)
        return Wording(to_segments(fallback, facts), by_ai=False)


def _is_banking(description: str, amount_cents: int, kind: AccountKind) -> bool:
    return (
        is_person_to_person(description)
        or is_card_payment(description, amount_cents, on_card=kind in OWED)
        or is_move_wording(description, amount_cents, on_card=kind is AccountKind.CREDIT_CARD)
        or is_fee(description, amount_cents)
    )


async def unsorted_merchants(session: AsyncSession, user_id: uuid.UUID) -> list[str]:
    """Merchant names the rules could not place.

    Payments to people, card payments, transfers and bank charges are never included.
    """
    rows = await session.execute(
        select(
            Transaction.merchant_key,
            Transaction.description,
            Transaction.amount_cents,
            Account.kind,
        )
        .join(Account, Account.id == Transaction.account_id)
        .where(
            Transaction.user_id == user_id,
            Transaction.category == Category.UNCATEGORIZED,
            Transaction.category_source == CategorySource.NONE,
            Transaction.amount_cents < 0,
        )
    )
    names: set[str] = set()
    private: set[str] = set()
    for merchant, description, cents, kind in rows:
        names.add(merchant)
        if any(_is_banking(name, cents, kind) for name in (description, merchant)):
            private.add(merchant)
    return sorted(names - private)[:MERCHANTS_PER_REQUEST]


async def sort_merchants(
    session: AsyncSession, user_id: uuid.UUID, assistant: Assistant, merchants: Sequence[str]
) -> int:
    """Returns how many transactions got a category."""
    choices = check_choices(await assistant.sort_merchants(merchants), len(merchants))
    # The person may have sorted some of these while the AI was working. Their choice wins.
    await lock_sorting(session, user_id)
    # The AI only sees purchases, so an answer for deposits does not settle them.
    rules = await session.scalars(
        select(MerchantRule).where(MerchantRule.user_id == user_id, ~MerchantRule.is_money_in)
    )
    remembered = {rule.merchant_key for rule in rules if not is_old_ai_fee(rule)}
    for index, category in choices.items():
        if merchants[index] not in remembered:
            await apply_rule(session, user_id, merchants[index], category, CategorySource.AI)
    return await resort(session, user_id)
