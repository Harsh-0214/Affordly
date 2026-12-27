import uuid
from dataclasses import dataclass
from datetime import date, timedelta

from sqlalchemy import delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from affordly.domain.challenges import (
    Challenge,
    ChallengeKind,
    ChallengeStatus,
    Offer,
    Progress,
    check,
    find_offers,
)
from affordly.domain.recap import month_recap
from affordly.domain.spending import monthly_totals
from affordly.errors import AppError, not_found
from affordly.models import ChallengeRow
from affordly.services.goals import add_deposit
from affordly.services.snapshot import Snapshot, load_snapshot
from affordly.services.sorting import lock_sorting

MOST_AT_ONCE = 3
STILL_ON = frozenset({ChallengeStatus.RUNNING, ChallengeStatus.WAITING})


@dataclass(frozen=True)
class TakenOn:
    row: ChallengeRow
    progress: Progress


@dataclass(frozen=True)
class Challenges:
    offers: list[Offer]
    taken_on: list[TakenOn]
    """The newest first."""


def _own_wants(money: Snapshot) -> set[str]:
    return {own.key for own in money.own_categories if not own.is_need}


def _challenge(row: ChallengeRow) -> Challenge:
    return Challenge(
        ChallengeKind(row.kind),
        row.category,
        row.starts_on,
        row.ends_on,
        row.target_cents,
        row.target_days,
        row.usual_cents,
    )


async def load_challenges(session: AsyncSession, user_id: uuid.UUID, today: date) -> Challenges:
    money = await load_snapshot(session, user_id, today)
    wants = _own_wants(money)
    rows = await session.scalars(
        select(ChallengeRow)
        .where(ChallengeRow.user_id == user_id)
        .order_by(ChallengeRow.starts_on.desc(), ChallengeRow.kind, ChallengeRow.id)
    )
    taken_on = [TakenOn(row, check(_challenge(row), money.entries, wants, today)) for row in rows]
    offers: list[Offer] = []
    running = [taken for taken in taken_on if taken.progress.status in STILL_ON]
    if money.data_through and len(running) < MOST_AT_ONCE:
        recap = month_recap(money.entries, monthly_totals(money.entries), None)
        busy = {(taken.row.kind, taken.row.category) for taken in running}
        offers = [
            offer
            for offer in find_offers(
                money.entries,
                money.typical.by_category,
                wants,
                recap.try_category if recap else None,
                money.data_through,
            )
            if (offer.kind, offer.category) not in busy
        ]
    return Challenges(offers, taken_on)


async def take_on(
    session: AsyncSession,
    user_id: uuid.UUID,
    kind: ChallengeKind,
    category: str | None,
    today: date,
) -> None:
    """Only what is on offer now, with our own numbers. It starts tomorrow, so today is safe."""
    # One request at a time for each person, so a double press cannot start it twice.
    await lock_sorting(session, user_id)
    offers = (await load_challenges(session, user_id, today)).offers
    offer = next((o for o in offers if (o.kind, o.category) == (kind, category)), None)
    if offer is None:
        raise AppError(409, "not_on_offer", "That challenge is not on offer any more. Pick again.")
    session.add(
        ChallengeRow(
            user_id=user_id,
            kind=offer.kind,
            category=offer.category,
            starts_on=today + timedelta(days=1),
            ends_on=today + timedelta(days=offer.days),
            target_cents=offer.target_cents,
            target_days=offer.target_days,
            usual_cents=offer.usual_cents,
        )
    )


async def settle(
    session: AsyncSession,
    user_id: uuid.UUID,
    challenge_id: uuid.UUID,
    goal_id: uuid.UUID | None,
    today: date,
) -> None:
    """Close a challenge that was won, and put what it saved toward a goal if asked."""
    taken_on = (await load_challenges(session, user_id, today)).taken_on
    found = next((taken for taken in taken_on if taken.row.id == challenge_id), None)
    if found is None:
        raise not_found("challenge")
    if found.progress.status is not ChallengeStatus.WON:
        raise AppError(422, "not_won_yet", "This challenge is not won yet.")
    # Only one of two requests at the same moment changes the row, so nothing is added twice.
    changed = await session.scalar(
        update(ChallengeRow)
        .where(ChallengeRow.id == challenge_id, ChallengeRow.is_settled.is_(False))
        .values(is_settled=True)
        .returning(ChallengeRow.id)
    )
    if changed and goal_id and found.progress.saved_cents:
        await add_deposit(session, user_id, goal_id, found.progress.saved_cents)


async def drop(session: AsyncSession, user_id: uuid.UUID, challenge_id: uuid.UUID) -> None:
    removed = await session.scalar(
        delete(ChallengeRow)
        .where(ChallengeRow.id == challenge_id, ChallengeRow.user_id == user_id)
        .returning(ChallengeRow.id)
    )
    if removed is None:
        raise not_found("challenge")
