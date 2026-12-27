from datetime import date
from typing import Annotated

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict, Field

from affordly.api.fields import AnyCategory
from affordly.auth import CurrentUser, Session
from affordly.domain.recurring import Rhythm
from affordly.domain.worth import Leak, LeakKind, Opinion
from affordly.services.snapshot import load_snapshot, today_for
from affordly.services.worth import load_review, set_opinion

router = APIRouter(prefix="/worth-it", tags=["insights"])


class ShopRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    merchant: str
    category: AnyCategory
    times_a_month: int
    monthly_cents: int
    each_cents: int
    rhythm: Rhythm | None


class LeakRead(ShopRead):
    kind: LeakKind


class CuttingRead(BaseModel):
    merchant: str
    decided_on: date
    before_cents: int
    days: int
    since_cents: int
    saved_cents: int | None


class NeedRead(BaseModel):
    category: AnyCategory
    monthly_cents: int


class BoostRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    name: str
    months_sooner: int


class ReviewRead(BaseModel):
    """Every amount is for a usual month."""

    waste: list[LeakRead]
    waste_cents: int
    maybe: list[LeakRead]
    maybe_cents: int
    cutting: list[CuttingRead]
    kept: list[ShopRead]
    needs: list[NeedRead]
    needs_cents: int
    wants_cents: int
    income_cents: int | None
    boost: BoostRead | None


class ReviewResponse(BaseModel):
    review: ReviewRead | None


class OpinionUpdate(BaseModel):
    merchant: Annotated[str, Field(min_length=1, max_length=80, pattern=r"^[^\x00]*$")]
    opinion: Opinion | None


def _leaks(leaks: list[Leak]) -> list[LeakRead]:
    return [LeakRead.model_validate({**vars(leak.shop), "kind": leak.kind}) for leak in leaks]


@router.get("")
async def read_review(user: CurrentUser, session: Session) -> ReviewResponse:
    money = await load_snapshot(session, user.id, today_for(user))
    if money.data_through is None:
        return ReviewResponse(review=None)
    review = await load_review(session, user.id, money)
    return ReviewResponse(
        review=ReviewRead(
            waste=_leaks(review.waste),
            waste_cents=review.waste_cents,
            maybe=_leaks(review.maybe),
            maybe_cents=review.maybe_cents,
            cutting=[
                CuttingRead(
                    merchant=progress.decision.merchant,
                    decided_on=progress.decision.decided_on,
                    before_cents=progress.decision.before_cents,
                    days=progress.days,
                    since_cents=progress.since_cents,
                    saved_cents=progress.saved_cents,
                )
                for progress in review.cutting
            ],
            kept=[ShopRead.model_validate(shop) for shop in review.kept],
            needs=[
                NeedRead(category=category, monthly_cents=cents)
                for category, cents in review.needs.items()
            ],
            needs_cents=review.needs_cents,
            wants_cents=review.wants_cents,
            income_cents=money.income_cents,
            boost=BoostRead.model_validate(review.boost) if review.boost else None,
        )
    )


@router.put("/opinions", status_code=204)
async def update_opinion(body: OpinionUpdate, user: CurrentUser, session: Session) -> None:
    await set_opinion(session, user.id, body.merchant, body.opinion, today_for(user))
    await session.commit()
