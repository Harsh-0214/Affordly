import uuid
from datetime import date

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict

from affordly.api.fields import AnyCategory
from affordly.auth import CurrentUser, Session
from affordly.domain.challenges import ChallengeKind, ChallengeStatus
from affordly.services.challenges import drop, load_challenges, settle, take_on
from affordly.services.snapshot import today_for

router = APIRouter(prefix="/challenges", tags=["goals"])


class OfferRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    kind: ChallengeKind
    category: AnyCategory | None
    days: int
    target_cents: int
    target_days: int
    usual_cents: int
    """What the same number of days normally costs."""


class ChallengeRead(BaseModel):
    id: uuid.UUID
    kind: ChallengeKind
    category: AnyCategory | None
    starts_on: date
    ends_on: date
    target_cents: int
    target_days: int
    status: ChallengeStatus
    spent_cents: int
    quiet_days: int
    known_through: date | None
    """The day up to which the statements that matter for it have been imported."""
    saved_cents: int
    """Only once it is won."""
    is_settled: bool


class ChallengeList(BaseModel):
    offers: list[OfferRead]
    challenges: list[ChallengeRead]
    """The newest first."""


class ChallengeInput(BaseModel):
    kind: ChallengeKind
    category: AnyCategory | None = None


class SettleInput(BaseModel):
    goal_id: uuid.UUID | None = None
    """Where to put what was saved. None only closes the challenge."""


@router.get("")
async def read_challenges(user: CurrentUser, session: Session) -> ChallengeList:
    found = await load_challenges(session, user.id, today_for(user))
    return ChallengeList(
        offers=[OfferRead.model_validate(offer) for offer in found.offers],
        challenges=[
            ChallengeRead(
                id=taken.row.id,
                kind=taken.row.kind,
                category=taken.row.category,
                starts_on=taken.row.starts_on,
                ends_on=taken.row.ends_on,
                target_cents=taken.row.target_cents,
                target_days=taken.row.target_days,
                status=taken.progress.status,
                spent_cents=max(taken.progress.spent_cents, 0),
                quiet_days=taken.progress.quiet_days,
                known_through=taken.progress.known_through,
                saved_cents=taken.progress.saved_cents,
                is_settled=taken.row.is_settled,
            )
            for taken in found.taken_on
        ],
    )


@router.post("", status_code=204)
async def start_challenge(body: ChallengeInput, user: CurrentUser, session: Session) -> None:
    await take_on(session, user.id, body.kind, body.category, today_for(user))
    await session.commit()


@router.post("/{challenge_id}/settle", status_code=204)
async def settle_challenge(
    challenge_id: uuid.UUID, body: SettleInput, user: CurrentUser, session: Session
) -> None:
    await settle(session, user.id, challenge_id, body.goal_id, today_for(user))
    await session.commit()


@router.delete("/{challenge_id}", status_code=204)
async def delete_challenge(challenge_id: uuid.UUID, user: CurrentUser, session: Session) -> None:
    await drop(session, user.id, challenge_id)
    await session.commit()
