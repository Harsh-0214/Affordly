import uuid
from collections.abc import Mapping

from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from affordly.domain.periods import PayFrequency, monthly_pay
from affordly.domain.work import WorkStatus
from affordly.models import Profile


async def load_profile(session: AsyncSession, user_id: uuid.UUID) -> Profile:
    return await session.get(Profile, user_id) or Profile(user_id=user_id)


async def save_profile(
    session: AsyncSession, user_id: uuid.UUID, changes: Mapping[str, object]
) -> None:
    if changes:
        await session.execute(
            insert(Profile)
            .values(user_id=user_id, **changes)
            .on_conflict_do_update(index_elements=["user_id"], set_=dict(changes))
        )


def has_no_pay_for_now(profile: Profile) -> bool:
    """Between jobs, with no other regular money typed in. That is an answer, not a gap."""
    has_pay = profile.pay_cents is not None and profile.pay_frequency is not None
    return profile.work_status == WorkStatus.BETWEEN_JOBS and not has_pay


def monthly_income(profile: Profile) -> int | None:
    """None means we have to ask."""
    if has_no_pay_for_now(profile):
        return 0
    if profile.pay_cents is None or profile.pay_frequency is None:
        return None
    return monthly_pay(profile.pay_cents, PayFrequency(profile.pay_frequency))
