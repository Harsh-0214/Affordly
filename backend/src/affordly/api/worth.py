import uuid
from datetime import date
from typing import Annotated

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict, Field

from affordly.api.explanations import ExplanationRead, explanation_read
from affordly.api.fields import AnyCategory
from affordly.auth import CurrentUser, Session
from affordly.domain.recurring import Rhythm
from affordly.domain.sides import Judge, PatternKind, look_back
from affordly.domain.worth import Leak, LeakKind, Opinion
from affordly.services.sides import MOST_SHOPS_TO_RATE, load_opinions, shops_to_rate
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


class SidesRead(BaseModel):
    """Spent on needs, on what was worth it, on regrets, and on what is not rated yet."""

    model_config = ConfigDict(from_attributes=True)

    need_cents: int
    good_cents: int
    bad_cents: int
    open_cents: int


class CategorySidesRead(SidesRead):
    category: AnyCategory


class MonthSidesRead(SidesRead):
    month: str
    categories: list[CategorySidesRead]


class PatternRead(BaseModel):
    kind: PatternKind
    explanation: ExplanationRead
    how: str
    merchant: str | None
    category: AnyCategory | None


class RegretRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    merchant: str
    category: AnyCategory
    times: int
    cents: int
    is_cutting: bool = False
    """They already said they want to cut back there."""


class PurchaseRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    posted_on: date
    amount_cents: int


class ToRateRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    merchant: str
    category: AnyCategory
    cents: int
    purchases: list[PurchaseRead]


class PictureRead(BaseModel):
    months: list[MonthSidesRead]
    """The last year at most, oldest first."""
    patterns: list[PatternRead]
    regrets: list[RegretRead]
    monthly_bad_cents: int
    days_clear: int | None
    boost: BoostRead | None
    to_rate: list[ToRateRead]
    to_rate_count: int
    """How many shops are left in all. Only the biggest are listed."""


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


@router.get("/picture")
async def read_picture(user: CurrentUser, session: Session) -> PictureRead:
    """Good buys and regrets: how much of each, where the regrets come from, what is not rated."""
    money = await load_snapshot(session, user.id, today_for(user))
    opinions = await load_opinions(session, user.id)
    report = look_back(money.entries, Judge(opinions, money.needs), money.all_goals)
    waiting = (
        await shops_to_rate(session, user.id, money.data_through) if money.data_through else []
    )
    return PictureRead(
        months=[
            MonthSidesRead(
                **vars(found.total),
                month=str(found.month),
                categories=[
                    CategorySidesRead(**vars(sides), category=category)
                    for category, sides in found.categories.items()
                ],
            )
            for found in report.months
        ],
        patterns=[
            PatternRead(
                kind=pattern.kind,
                explanation=explanation_read(pattern.segments, pattern.facts),
                how=pattern.how,
                merchant=pattern.merchant,
                category=pattern.category,
            )
            for pattern in report.patterns
        ],
        regrets=[
            RegretRead(**vars(regret), is_cutting=opinions.get(regret.merchant) is Opinion.CUT)
            for regret in report.regrets
        ],
        monthly_bad_cents=report.monthly_bad_cents,
        days_clear=report.days_clear,
        boost=BoostRead.model_validate(report.boost) if report.boost else None,
        to_rate=[ToRateRead.model_validate(shop) for shop in waiting[:MOST_SHOPS_TO_RATE]],
        to_rate_count=len(waiting),
    )


@router.put("/opinions", status_code=204)
async def update_opinion(body: OpinionUpdate, user: CurrentUser, session: Session) -> None:
    await set_opinion(session, user.id, body.merchant, body.opinion, today_for(user))
    await session.commit()
