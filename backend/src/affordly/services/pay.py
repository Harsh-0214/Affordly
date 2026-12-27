"""Pay from work: what the statements show, and whether to ask about it."""

import uuid
from dataclasses import dataclass
from datetime import date

from sqlalchemy.ext.asyncio import AsyncSession

from affordly.domain.pay import KnownPay, PaySource, pay_offer, pay_summary
from affordly.domain.periods import PayFrequency
from affordly.domain.work import WorkStatus
from affordly.services.ledger import load_entries
from affordly.services.profile import load_profile


@dataclass(frozen=True)
class FoundPay:
    sources: list[PaySource]
    offer: PaySource | None


async def find_pay_sources(session: AsyncSession, user_id: uuid.UUID, today: date) -> FoundPay:
    sources = pay_summary(await load_entries(session, user_id), today)
    profile = await load_profile(session, user_id)
    frequency = PayFrequency(profile.pay_frequency) if profile.pay_frequency else None
    known = KnownPay(
        profile.pay_cents,
        frequency,
        profile.declined_pay_cents,
        profile.declined_pay_from,
        profile.work_status_on if profile.work_status == WorkStatus.BETWEEN_JOBS else None,
    )
    return FoundPay(sources, pay_offer(sources, known))
