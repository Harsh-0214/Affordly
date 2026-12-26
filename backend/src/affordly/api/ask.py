from collections.abc import AsyncIterator
from dataclasses import dataclass
from functools import lru_cache
from typing import Annotated, Literal

from anthropic import AsyncAnthropic
from fastapi import APIRouter, Depends
from limits import parse
from pydantic import BaseModel, StringConstraints

from affordly.ai.agent import Agent, Asked
from affordly.ai.fake import fake_agent
from affordly.api.fields import PositiveCents
from affordly.auth import CurrentUser, Session
from affordly.config import get_settings
from affordly.domain.affordability import Verdict
from affordly.domain.claims import is_used
from affordly.domain.facts import FactKind
from affordly.rate_limit import check_limit
from affordly.services.affordability import Missing, missing_details
from affordly.services.ask import Reply, ReplyStatus, WhyBuiltIn, answer
from affordly.services.snapshot import Snapshot, load_snapshot, today_for

router = APIRouter(prefix="/ask", tags=["ask"])

PER_PERSON = parse("20 per hour")
SECONDS_PER_CALL = 25.0


class AskQuestion(BaseModel):
    question: Annotated[
        str,
        StringConstraints(
            strip_whitespace=True, min_length=3, max_length=300, pattern=r"^[^\x00-\x1f]*$"
        ),
    ]
    price_cents: PositiveCents | None = None


class AskProgress(BaseModel):
    type: Literal["progress"] = "progress"
    tool: str


class FactShown(BaseModel):
    label: str
    kind: FactKind
    value: int | str
    used: bool
    """The answer says this figure or date."""


class SectionRead(BaseModel):
    name: str | None
    facts: list[FactShown]


class StepRead(BaseModel):
    tool: str
    failed: bool
    sections: list[SectionRead]


class AskReply(BaseModel):
    type: Literal["reply"] = "reply"
    status: ReplyStatus
    text: str
    verdict: Verdict | None
    steps: list[StepRead]
    why_built_in: WhyBuiltIn | None
    """Set when Claude did not write the answer."""


class AskNeedsDetails(BaseModel):
    type: Literal["needs_details"] = "needs_details"
    missing: list[Missing]


@lru_cache
def configured_agent() -> Agent | None:
    settings = get_settings()
    if settings.ai_mode == "fake":
        return fake_agent()
    if settings.anthropic_api_key and settings.anthropic_model:
        key = settings.anthropic_api_key.get_secret_value()
        client = AsyncAnthropic(api_key=key, timeout=SECONDS_PER_CALL, max_retries=1)
        return Agent(client, settings.anthropic_model)
    return None


@dataclass(frozen=True)
class _Ready:
    agent: Agent | WhyBuiltIn
    snapshot: Snapshot
    asked: Asked


async def _prepare(
    body: AskQuestion,
    user: CurrentUser,
    session: Session,
    configured: Annotated[Agent | None, Depends(configured_agent)],
) -> _Ready:
    """Everything that can be refused happens here, before the reply starts to stream."""
    today = today_for(user)
    snapshot = await load_snapshot(session, user.id, today)
    # Give the database connection back. The agent never needs it.
    await session.commit()
    agent: Agent | WhyBuiltIn
    if configured is None:
        agent = WhyBuiltIn.AI_NOT_SET_UP
    elif not user.ai_enabled:
        agent = WhyBuiltIn.AI_OFF
    else:
        agent = configured
        if not missing_details(snapshot):
            await check_limit(PER_PERSON, "ask-person", str(user.id))
            daily = parse(f"{get_settings().agent_daily_limit} per day")
            await check_limit(daily, "ask-server", "all")
    return _Ready(agent, snapshot, Asked(body.question, body.price_cents, today))


def _shown(reply: Reply) -> AskReply:
    return AskReply(
        status=reply.status,
        text=reply.text,
        verdict=reply.verdict,
        why_built_in=reply.why_built_in,
        steps=[
            StepRead(
                tool=step.tool,
                failed=step.result is None,
                sections=[
                    SectionRead(
                        name=section.name,
                        facts=[
                            FactShown(
                                label=fact.meaning,
                                kind=fact.kind,
                                value=fact.value,
                                used=is_used(fact, reply.text),
                            )
                            for fact in section.facts
                        ],
                    )
                    for section in (step.result.sections if step.result else [])
                ],
            )
            for step in reply.steps
        ],
    )


@router.post("")
async def ask(
    ready: Annotated[_Ready, Depends(_prepare)],
) -> AsyncIterator[AskProgress | AskNeedsDetails | AskReply]:
    """One JSON object a line: a line for each step, then the reply."""
    missing = missing_details(ready.snapshot)
    if missing:
        yield AskNeedsDetails(missing=missing)
        return
    async for event in answer(ready.agent, ready.snapshot, ready.asked):
        yield _shown(event) if isinstance(event, Reply) else AskProgress(tool=event)
