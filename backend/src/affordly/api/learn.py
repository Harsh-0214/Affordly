from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends
from limits import parse
from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from affordly.ai.agent import Agent
from affordly.ai.teacher import Lookup, Said
from affordly.api.ask import configured_agent
from affordly.auth import CurrentUser, Session
from affordly.config import get_settings
from affordly.domain.lessons import LIBRARY, tips_for
from affordly.rate_limit import check_limit
from affordly.services.ask import WhyBuiltIn
from affordly.services.learn import ChatStatus, teach
from affordly.services.snapshot import today_for

router = APIRouter(prefix="/learn", tags=["learn"])

PER_PERSON = parse("30 per hour")
NO_CONTROLS = r"^[^\x00-\x09\x0b-\x1f]*$"
"""New lines are fine. Other control characters are not."""


class _Read(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class SourceRead(_Read):
    name: str
    url: str


class KeyNumberRead(_Read):
    label: str
    value: str


class QuestionRead(_Read):
    question: str
    answer: str


class MoveRead(_Read):
    title: str
    text: str


class LessonRead(_Read):
    id: str
    group: str
    title: str
    hook: str
    summary: str
    numbers: list[KeyNumberRead]
    questions: list[QuestionRead]
    moves: list[MoveRead]
    traps: list[str]
    sources: list[SourceRead]


class QuickTipRead(_Read):
    text: str
    lesson: str


class LearnRead(BaseModel):
    last_verified: date
    how_verified: str
    lessons: list[LessonRead]
    tips: list[QuickTipRead]


class SaidEarlier(BaseModel):
    question: Annotated[str, StringConstraints(max_length=500, pattern=NO_CONTROLS)]
    answer: Annotated[str, StringConstraints(max_length=2_000, pattern=NO_CONTROLS)]


class ChatQuestion(BaseModel):
    question: Annotated[
        str,
        StringConstraints(
            strip_whitespace=True, min_length=3, max_length=500, pattern=r"^[^\x00-\x1f]*$"
        ),
    ]
    earlier: Annotated[list[SaidEarlier], Field(max_length=6)] = []


class LessonLink(_Read):
    id: str
    title: str


class ChatReply(_Read):
    status: ChatStatus
    text: str
    lessons: list[LessonLink]
    unchecked: list[str]
    """Figures that are in none of our lessons, so the person should check them."""
    why_built_in: WhyBuiltIn | None


@router.get("")
async def read_lessons(user: CurrentUser) -> LearnRead:
    return LearnRead(
        last_verified=LIBRARY.last_verified,
        how_verified=LIBRARY.how_verified,
        lessons=[LessonRead.model_validate(lesson) for lesson in LIBRARY.lessons],
        tips=[QuickTipRead.model_validate(tip) for tip in tips_for(today_for(user))],
    )


@router.post("/chat")
async def chat(
    body: ChatQuestion,
    user: CurrentUser,
    session: Session,
    configured: Annotated[Agent | None, Depends(configured_agent)],
) -> ChatReply:
    lookup = Lookup(
        body.question,
        [Said(said.question, said.answer) for said in body.earlier],
        today_for(user),
    )
    agent: Agent | WhyBuiltIn
    if configured is None:
        agent = WhyBuiltIn.AI_NOT_SET_UP
    elif not user.ai_enabled:
        agent = WhyBuiltIn.AI_OFF
    else:
        agent = configured
        await check_limit(PER_PERSON, "learn-person", str(user.id))
        # Shared with Ask Affordly, so together they stay inside one daily bill.
        daily = parse(f"{get_settings().agent_daily_limit} per day")
        await check_limit(daily, "ask-server", "all")
    # Give the database connection back. The answer never needs it.
    await session.commit()
    return ChatReply.model_validate(await teach(agent, lookup))
