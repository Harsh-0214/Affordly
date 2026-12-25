from datetime import date
from typing import Annotated, Literal

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict, Field

from affordly.ai.assistant import Topic
from affordly.api.assistant import AllowedAssistant
from affordly.api.explanations import AiExplanationRead, ExplanationRead, explanation_read
from affordly.api.fields import Cents
from affordly.auth import CurrentUser, Session
from affordly.domain.facts import to_segments
from affordly.domain.house import (
    HIGHEST_PRICE_CENTS,
    HousePlan,
    HouseResult,
    LeverKind,
    Province,
    plan_house,
)
from affordly.domain.house_text import house_facts, house_text
from affordly.domain.mortgage_rules import RULES
from affordly.errors import not_found
from affordly.services.assistant import explain
from affordly.services.house import load_house_plan, remove_house_plan, save_house_plan
from affordly.services.snapshot import today_for

router = APIRouter(prefix="/house", tags=["house"])


class HousePlanFields(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    price_cents: Annotated[int, Field(ge=1_000_000, le=HIGHEST_PRICE_CENTS)]
    province: Province
    saved_cents: Cents
    monthly_cents: Cents
    down_payment_cents: Cents | None = None
    gross_income_cents: Cents
    debt_cents: Cents = 0
    rate_bps: Annotated[int, Field(ge=0, le=2_500)]
    amortization_years: Literal[15, 20, 25, 30] = 25
    first_home_or_new: bool
    property_tax_cents: Cents | None = None
    heating_cents: Cents | None = None
    condo_fee_cents: Cents = 0


class MortgageRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    down_payment_cents: int
    minimum_down_cents: int
    is_insured: bool
    premium_cents: int
    premium_tax_cents: int
    loan_cents: int
    amortization_years: int
    payment_cents: int


class CostsRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    property_tax_cents: int
    heating_cents: int
    condo_fee_cents: int
    total_cents: int


class LeverRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    kind: LeverKind
    amount_cents: int | None
    ready_on: date | None


class HouseResultRead(BaseModel):
    mortgage: MortgageRead
    costs: CostsRead
    closing_low_cents: int
    closing_high_cents: int
    cash_needed_cents: int
    cash_gap_cents: int
    ready_on: date | None
    stress_rate_bps: int
    income_needed_cents: int
    income_gap_cents: int
    price_by_income_cents: int
    price_by_savings_cents: int
    affordable_price_cents: int
    cash_levers: list[LeverRead]
    income_levers: list[LeverRead]
    explanation: ExplanationRead


class HouseResponse(BaseModel):
    plan: HousePlanFields | None
    result: HouseResultRead | None


class RuleRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    title: str
    summary: str
    status: Literal["verified", "unverified"]
    sources: list[str]


class UpcomingRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    date: date
    summary: str
    source: str


class RulesRead(BaseModel):
    version: str
    last_verified: date
    how_verified: str
    rules: list[RuleRead]
    upcoming: list[UpcomingRead]


def _to_result(plan: HousePlan, result: HouseResult) -> HouseResultRead:
    facts = house_facts(plan, result)
    return HouseResultRead(
        mortgage=MortgageRead.model_validate(result.mortgage),
        costs=CostsRead.model_validate(result.costs),
        closing_low_cents=result.closing_low_cents,
        closing_high_cents=result.closing_high_cents,
        cash_needed_cents=result.cash_needed_cents,
        cash_gap_cents=result.cash_gap_cents,
        ready_on=result.ready_on,
        stress_rate_bps=result.stress_rate_bps,
        income_needed_cents=result.income_needed_cents,
        income_gap_cents=result.income_gap_cents,
        price_by_income_cents=result.price_by_income_cents,
        price_by_savings_cents=result.price_by_savings_cents,
        affordable_price_cents=result.affordable_price_cents,
        cash_levers=[LeverRead.model_validate(lever) for lever in result.cash_levers],
        income_levers=[LeverRead.model_validate(lever) for lever in result.income_levers],
        explanation=explanation_read(to_segments(house_text(result), facts), facts),
    )


@router.get("")
async def read_house(user: CurrentUser, session: Session) -> HouseResponse:
    plan = await load_house_plan(session, user.id)
    if plan is None:
        return HouseResponse(plan=None, result=None)
    return HouseResponse(
        plan=HousePlanFields.model_validate(plan),
        result=_to_result(plan, plan_house(plan, today_for(user))),
    )


@router.put("")
async def update_house(body: HousePlanFields, user: CurrentUser, session: Session) -> HouseResponse:
    await save_house_plan(session, user.id, body.model_dump())
    await session.commit()
    return await read_house(user, session)


@router.delete("", status_code=204)
async def delete_house(user: CurrentUser, session: Session) -> None:
    await remove_house_plan(session, user.id)
    await session.commit()


@router.post("/explain")
async def explain_plan(
    user: CurrentUser, session: Session, assistant: AllowedAssistant
) -> AiExplanationRead:
    plan = await load_house_plan(session, user.id)
    if plan is None:
        raise not_found("house plan")
    await session.commit()
    result = plan_house(plan, today_for(user))
    facts = house_facts(plan, result)
    wording = await explain(assistant, Topic.HOUSE, result.verdict, facts, house_text(result))
    return AiExplanationRead(
        explanation=explanation_read(wording.segments, facts), by_ai=wording.by_ai
    )


@router.get("/rules")
async def read_rules(_: CurrentUser) -> RulesRead:
    return RulesRead(
        version=RULES.version,
        last_verified=RULES.last_verified,
        how_verified=RULES.how_verified,
        rules=[RuleRead.model_validate(rule) for rule in RULES.info],
        upcoming=[UpcomingRead.model_validate(change) for change in RULES.upcoming],
    )
