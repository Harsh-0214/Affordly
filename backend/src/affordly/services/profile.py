import uuid
from collections.abc import Mapping

from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from affordly.domain.periods import PayFrequency, monthly_pay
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


def monthly_income(profile: Profile) -> int | None:
    if profile.pay_cents is None or profile.pay_frequency is None:
        return None
    return monthly_pay(profile.pay_cents, PayFrequency(profile.pay_frequency))
