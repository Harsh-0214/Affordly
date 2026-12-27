"""The person's own text rules."""

import uuid
from datetime import date
from typing import Annotated

from fastapi import APIRouter
from pydantic import AfterValidator, BaseModel, ConfigDict, Field, StringConstraints

from affordly.api.fields import AnyCategory
from affordly.auth import CurrentUser, Session
from affordly.domain.text_rules import TextRule, fold
from affordly.services.bulk import MAX_IDS
from affordly.services.rules import list_rules, preview_rule, remove_rule, save_rule

router = APIRouter(prefix="/rules", tags=["rules"])


def _long_enough(text: str) -> str:
    if len(fold(text)) < 3:
        raise ValueError("Use at least 3 letters, so it does not catch everything.")
    return text


def _not_blank(text: str) -> str | None:
    return text if fold(text) else None


type RuleWords = Annotated[
    str, StringConstraints(strip_whitespace=True, max_length=60, pattern=r"^[^\x00-\x1f]*$")
]


class RuleText(BaseModel):
    text: Annotated[RuleWords, AfterValidator(_long_enough)]
    except_text: Annotated[RuleWords, AfterValidator(_not_blank)] | None = None


class RulePreviewRequest(RuleText):
    rule_id: uuid.UUID | None = None
    """The rule being changed, so its old words do not get in the way."""


class RuleInput(RuleText):
    category: AnyCategory
    leave_alone: Annotated[list[uuid.UUID], Field(max_length=MAX_IDS)] = []
    """Rows that fit but should stay in the category they are in, now and later."""


class TextRuleRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    text: str
    except_text: str | None
    category: AnyCategory
    count: int


class RuleList(BaseModel):
    rules: list[TextRuleRead]


class RuleMatchRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    posted_on: date
    description: str
    amount_cents: int
    category: AnyCategory


class RulePreviewRead(BaseModel):
    """What a rule would sort. `rows` holds the first 200, the odd ones out first."""

    model_config = ConfigDict(from_attributes=True)

    count: int
    out_cents: int
    in_cents: int
    by_hand: int
    rows: list[RuleMatchRead]


@router.get("")
async def read_rules(user: CurrentUser, session: Session) -> RuleList:
    rules = await list_rules(session, user.id)
    return RuleList(rules=[TextRuleRead.model_validate(rule) for rule in rules])


@router.post("/preview")
async def check_rule(
    body: RulePreviewRequest, user: CurrentUser, session: Session
) -> RulePreviewRead:
    """Changes nothing."""
    rule = TextRule(body.text, "", body.except_text)
    return RulePreviewRead.model_validate(await preview_rule(session, user.id, rule, body.rule_id))


async def _save(
    body: RuleInput, user: CurrentUser, session: Session, rule_id: uuid.UUID | None = None
) -> TextRuleRead:
    rule = TextRule(body.text, body.category, body.except_text)
    saved = await save_rule(session, user.id, rule, body.leave_alone, rule_id)
    await session.commit()
    return TextRuleRead.model_validate(saved)


@router.post("", status_code=201)
async def add_rule(body: RuleInput, user: CurrentUser, session: Session) -> TextRuleRead:
    """To take a new rule back, undo the change with the same ID as the rule."""
    return await _save(body, user, session)


@router.put("/{rule_id}")
async def change_rule(
    rule_id: uuid.UUID, body: RuleInput, user: CurrentUser, session: Session
) -> TextRuleRead:
    return await _save(body, user, session, rule_id)


@router.delete("/{rule_id}", status_code=204)
async def delete_rule(rule_id: uuid.UUID, user: CurrentUser, session: Session) -> None:
    await remove_rule(session, user.id, rule_id)
    await session.commit()
