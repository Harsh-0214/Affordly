"""Uses the AI when it is allowed and working, and the built-in wording when it is not."""

import logging
import uuid
from collections.abc import Sequence
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from affordly.ai.assistant import Assistant, AssistantFailed, ExplainRequest, Topic
from affordly.domain.categories import Category, CategorySource
from affordly.domain.categorize import is_person_to_person
from affordly.domain.drafts import DraftRejected, check_choices, check_draft
from affordly.domain.facts import Fact, Segment, to_segments
from affordly.models import MerchantRule, Transaction
from affordly.services.ledger import apply_rule
from affordly.services.sorting import lock_sorting, resort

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


async def unsorted_merchants(session: AsyncSession, user_id: uuid.UUID) -> list[str]:
    """Merchant names the rules could not place. Payments to people are never included."""
    names = await session.scalars(
        select(Transaction.merchant_key)
        .where(
            Transaction.user_id == user_id,
            Transaction.category == Category.UNCATEGORIZED,
            Transaction.category_source == CategorySource.NONE,
            Transaction.amount_cents < 0,
        )
        .distinct()
        .order_by(Transaction.merchant_key)
    )
    return [name for name in names if not is_person_to_person(name)][:MERCHANTS_PER_REQUEST]


async def sort_merchants(
    session: AsyncSession, user_id: uuid.UUID, assistant: Assistant, merchants: Sequence[str]
) -> int:
    """Returns how many transactions got a category."""
    choices = check_choices(await assistant.sort_merchants(merchants), len(merchants))
    # The person may have sorted some of these while the AI was working. Their choice wins.
    await lock_sorting(session, user_id)
    remembered = set(
        await session.scalars(
            select(MerchantRule.merchant_key).where(MerchantRule.user_id == user_id)
        )
    )
    for index, category in choices.items():
        if merchants[index] not in remembered:
            await apply_rule(session, user_id, merchants[index], category, CategorySource.AI)
    return await resort(session, user_id)
