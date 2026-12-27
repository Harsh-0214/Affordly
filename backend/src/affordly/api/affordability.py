from datetime import date
from typing import Annotated, Literal

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict, Field

from affordly.ai.assistant import Topic
from affordly.api.assistant import AllowedAssistant
from affordly.api.explanations import AiExplanationRead, ExplanationRead, explanation_read
from affordly.api.fields import PositiveCents, ShortName
from affordly.auth import CurrentUser, Session
from affordly.domain.affordability import Reason, Verdict, find_price
from affordly.domain.affordability_text import affordability_facts, affordability_text
from affordly.domain.facts import to_segments
from affordly.errors import AppError
from affordly.services.affordability import Assessment, Missing, assess, missing_details
from affordly.services.assistant import explain
from affordly.services.snapshot import Snapshot, load_snapshot, today_for

router = APIRouter(prefix="/affordability", tags=["affordability"])


class Question(BaseModel):
    item: ShortName
    price_cents: PositiveCents | None = None


class NeedsPrice(BaseModel):
    status: Literal["needs_price"] = "needs_price"


class NeedsDetails(BaseModel):
    status: Literal["needs_details"] = "needs_details"
    missing: list[Missing]


class GoalEffectRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    goal_id: str
    name: str
    planned_date: date
    delayed_date: date


class SoonerRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    months: int
    buy_date: date
    effects: list[GoalEffectRead]


class Working(BaseModel):
    """Every number behind the answer, so the person can check it."""

    cash_cents: int
    cash_updated_on: date | None
    cash_is_from_accounts: bool
    card_debt_cents: int
    set_aside_cents: int
    cushion_cents: int
    cushion_is_default: bool
    until_payday_cents: int
    """Bills and everyday spending up to `through`."""
    through: date
    next_payday: date | None
    """None when there is no regular pay. We then look 30 days ahead."""
    spare_now_cents: int
    income_cents: int
    typical_spending_cents: int
    typical_months_used: int
    scheduled_monthly_cents: int
    goal_saving_cents: int
    monthly_free_cents: int


class AnswerRead(BaseModel):
    status: Literal["answered"] = "answered"
    item: str
    price_cents: int
    verdict: Verdict
    reason: Reason
    months: int | None
    afford_date: date | None
    sooner: SoonerRead | None
    explanation: ExplanationRead
    working: Working


type AffordabilityResponse = Annotated[
    NeedsPrice | NeedsDetails | AnswerRead, Field(discriminator="status")
]


def _to_answer(item: str, snapshot: Snapshot, assessment: Assessment) -> AnswerRead:
    answer, money = assessment.answer, assessment.money
    facts = affordability_facts(answer, money)
    return AnswerRead(
        item=item,
        price_cents=answer.price_cents,
        verdict=answer.verdict,
        reason=answer.reason,
        months=answer.months,
        afford_date=answer.afford_date,
        sooner=SoonerRead.model_validate(answer.sooner) if answer.sooner else None,
        explanation=explanation_read(to_segments(affordability_text(answer), facts), facts),
        working=Working(
            cash_cents=money.cash_cents,
            cash_updated_on=snapshot.spending_money.updated_on if snapshot.spending_money else None,
            cash_is_from_accounts=snapshot.accounts_money is not None,
            card_debt_cents=money.card_debt_cents,
            set_aside_cents=money.set_aside_cents,
            cushion_cents=money.cushion_cents,
            cushion_is_default=snapshot.profile.cushion_cents is None,
            until_payday_cents=answer.needed_cents,
            through=money.through,
            next_payday=money.through if money.has_payday else None,
            spare_now_cents=answer.spare_now_cents,
            income_cents=money.income_cents,
            typical_spending_cents=money.typical_spending_cents,
            typical_months_used=snapshot.typical.months,
            scheduled_monthly_cents=money.scheduled_monthly_cents,
            goal_saving_cents=answer.goal_saving_cents,
            monthly_free_cents=answer.monthly_free_cents,
        ),
    )


@router.post("/explain")
async def explain_answer(
    body: Question, user: CurrentUser, session: Session, assistant: AllowedAssistant
) -> AiExplanationRead:
    """The item's name is never sent to the AI, only the computed facts."""
    price = body.price_cents or find_price(body.item)
    snapshot = await load_snapshot(session, user.id, today_for(user))
    assessment = assess(snapshot, price) if price else None
    if assessment is None:
        raise AppError(422, "no_answer_yet", "Ask the question first, then we can explain it.")
    await session.commit()
    answer = assessment.answer
    facts = affordability_facts(answer, assessment.money)
    wording = await explain(
        assistant, Topic.AFFORDABILITY, answer.verdict, facts, affordability_text(answer)
    )
    return AiExplanationRead(
        explanation=explanation_read(wording.segments, facts), by_ai=wording.by_ai
    )


@router.post("")
async def ask(body: Question, user: CurrentUser, session: Session) -> AffordabilityResponse:
    price = body.price_cents or find_price(body.item)
    if price is None:
        return NeedsPrice()
    snapshot = await load_snapshot(session, user.id, today_for(user))
    assessment = assess(snapshot, price)
    if assessment is None:
        return NeedsDetails(missing=missing_details(snapshot))
    return _to_answer(body.item, snapshot, assessment)
