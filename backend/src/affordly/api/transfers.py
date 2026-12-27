"""Payments between own accounts that the person sorted as something else."""

import uuid
from datetime import date

from fastapi import APIRouter
from pydantic import BaseModel

from affordly.api.fields import AnyCategory
from affordly.auth import CurrentUser, Session
from affordly.services import transfers

router = APIRouter(prefix="/transfers", tags=["transfers"])

MAX_SHOWN = 200


class ReviewItem(BaseModel):
    id: uuid.UUID
    posted_on: date
    description: str
    amount_cents: int
    category: AnyCategory
    """Where the person put it."""


class TransferReview(BaseModel):
    """What looks like a move between own accounts, but counts as something else right now."""

    count: int
    total_cents: int
    items: list[ReviewItem]
    """The newest ones, up to 200."""


class ReviewAnswer(BaseModel):
    accept: bool
    """True counts them as transfers. False leaves them, and does not ask again."""


class ReviewAnswered(BaseModel):
    updated: int


@router.get("/review")
async def read_review(user: CurrentUser, session: Session) -> TransferReview:
    found = await transfers.review(session, user.id)
    return TransferReview(
        count=len(found.doubts),
        total_cents=found.total_cents,
        items=[
            ReviewItem(
                id=uuid.UUID(doubt.row.id),
                posted_on=doubt.row.posted_on,
                description=doubt.row.description,
                amount_cents=doubt.row.amount_cents,
                category=doubt.category,
            )
            for doubt in found.doubts[:MAX_SHOWN]
        ],
    )


@router.post("/review")
async def answer_review(body: ReviewAnswer, user: CurrentUser, session: Session) -> ReviewAnswered:
    updated = await transfers.answer(session, user.id, accept=body.accept)
    await session.commit()
    return ReviewAnswered(updated=updated)
