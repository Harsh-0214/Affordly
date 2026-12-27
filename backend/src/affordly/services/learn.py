"""Answer a general money question with Claude, or with the closest lesson when we cannot."""

import logging
from dataclasses import dataclass, field
from enum import StrEnum

from affordly.ai.agent import Agent, AgentFailed
from affordly.ai.teacher import Lookup, TeacherOutput, ask_teacher
from affordly.domain.claims import unsupported
from affordly.domain.lessons import LIBRARY, Lesson, closest_answer
from affordly.services.ask import WhyBuiltIn

logger = logging.getLogger("affordly.ai")


class ChatStatus(StrEnum):
    ANSWERED = "answered"
    OWN_MONEY = "own_money"
    OFF_TOPIC = "off_topic"
    NO_MATCH = "no_match"


@dataclass(frozen=True)
class ChatAnswer:
    status: ChatStatus
    text: str
    lessons: list[Lesson] = field(default_factory=list)
    unchecked: list[str] = field(default_factory=list)
    """Figures in the answer that are in none of our lessons."""
    why_built_in: WhyBuiltIn | None = None


# Ours, not Claude's, so a trick question cannot make the app say something else here.
_OWN_MONEY = ChatAnswer(
    ChatStatus.OWN_MONEY,
    "That one needs your own numbers, and I can't see those from here. Ask Affordly can, so take"
    " it there.",
)
_OFF_TOPIC = ChatAnswer(
    ChatStatus.OFF_TOPIC,
    "I only know about money, sadly. Ask me about accounts, taxes, mortgages, credit or debt.",
)

_LESSON_TEXT = LIBRARY.as_text()


async def teach(agent: Agent | WhyBuiltIn, lookup: Lookup) -> ChatAnswer:
    if isinstance(agent, WhyBuiltIn):
        return from_lessons(lookup.question, agent)
    try:
        return _checked(await ask_teacher(agent, lookup), lookup)
    except AgentFailed as exc:
        # The reason only. Never the question or the answer.
        logger.warning("The Learn chat used a lesson: %s", exc)
        return from_lessons(lookup.question, WhyBuiltIn.AI_FAILED)


def _checked(output: TeacherOutput, lookup: Lookup) -> ChatAnswer:
    if output.kind == "own_money":
        return _OWN_MONEY
    if output.kind == "off_topic":
        return _OFF_TOPIC
    text = output.text.strip()
    # Only what the person typed counts as known. An earlier answer could be wrong.
    asked = " ".join([*(said.question for said in lookup.earlier), lookup.question])
    known = f"{_LESSON_TEXT}\n{asked}\n{lookup.today:%B %-d, %Y}"
    found = (LIBRARY.find(lesson) for lesson in dict.fromkeys(output.lessons))
    return ChatAnswer(
        ChatStatus.ANSWERED,
        text,
        lessons=[lesson for lesson in found if lesson][:2],
        unchecked=list(dict.fromkeys(unsupported(text, [], known))),
    )


def from_lessons(question: str, why: WhyBuiltIn) -> ChatAnswer:
    match = closest_answer(question)
    if match is None:
        return ChatAnswer(
            ChatStatus.NO_MATCH,
            "We don't have a lesson on that yet. Try it with fewer words, or name the account or"
            " topic, such as TFSA, mortgage or credit score.",
            why_built_in=why,
        )
    lesson, text = match
    return ChatAnswer(ChatStatus.ANSWERED, text, lessons=[lesson], why_built_in=why)
