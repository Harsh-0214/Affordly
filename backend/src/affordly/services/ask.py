"""Answer a question with the agent, or with our own words when the agent cannot."""

import logging
from collections.abc import AsyncIterator
from dataclasses import dataclass
from enum import StrEnum

from affordly.ai.agent import Agent, AgentFailed, AgentOutput, Asked, Step, Trace, run_agent
from affordly.domain.affordability import Verdict, find_price
from affordly.domain.affordability_text import affordability_facts, affordability_text
from affordly.domain.facts import fact_text, fill_in
from affordly.domain.money import decimal_text
from affordly.services.affordability import assess
from affordly.services.agent_tools import MoneyTools
from affordly.services.snapshot import Snapshot

logger = logging.getLogger("affordly.ai")


class ReplyStatus(StrEnum):
    ANSWERED = "answered"
    NEEDS_PRICE = "needs_price"
    OFF_TOPIC = "off_topic"


class WhyBuiltIn(StrEnum):
    AI_NOT_SET_UP = "ai_not_set_up"
    AI_OFF = "ai_off"
    AI_FAILED = "ai_failed"


@dataclass(frozen=True)
class Reply:
    status: ReplyStatus
    text: str
    verdict: Verdict | None
    steps: list[Step]
    why_built_in: WhyBuiltIn | None = None


# Ours, not Claude's, so a trick question cannot make the app say something else here.
_FIXED = {
    "needs_price": Reply(
        ReplyStatus.NEEDS_PRICE, "How much does it cost? We never guess a price.", None, []
    ),
    "off_topic": Reply(
        ReplyStatus.OFF_TOPIC,
        "I can only answer questions about your own spending, bills, savings and goals."
        " For how accounts, taxes or mortgages work, ask in Learn.",
        None,
        [],
    ),
}


async def answer(
    agent: Agent | WhyBuiltIn, snapshot: Snapshot, asked: Asked, trace: Trace | None = None
) -> AsyncIterator[str | Reply]:
    """Yield the name of each tool as it starts, then the reply. It always ends with a reply."""
    if isinstance(agent, WhyBuiltIn):
        yield built_in_answer(snapshot, asked, agent)
        return
    trace = trace or Trace()
    tools = MoneyTools(snapshot, asked.question, asked.price_cents)
    try:
        async for event in run_agent(agent, asked, tools, trace):
            yield _reply(event, trace) if isinstance(event, AgentOutput) else event
    except AgentFailed as exc:
        # The reason only. Never the question, the draft or any figure.
        logger.warning("Ask Affordly used the built-in answer: %s", exc)
        yield built_in_answer(snapshot, asked, WhyBuiltIn.AI_FAILED)
    except Exception as exc:
        # The reply has started to stream, so an error page is no longer possible.
        logger.error("Ask Affordly broke: %s", type(exc).__name__)
        yield built_in_answer(snapshot, asked, WhyBuiltIn.AI_FAILED)


def _reply(output: AgentOutput, trace: Trace) -> Reply:
    if output.kind != "answer":
        return _FIXED[output.kind]
    verdict = None if output.verdict == "none" else Verdict(output.verdict)
    return Reply(ReplyStatus.ANSWERED, output.text.strip(), verdict, trace.steps)


def built_in_answer(snapshot: Snapshot, asked: Asked, why: WhyBuiltIn) -> Reply:
    """The same tools without Claude. It cannot read a question, so it says what it covers."""
    price = asked.price_cents or find_price(asked.question)
    tools = MoneyTools(snapshot, asked.question, price)
    if price and (assessment := assess(snapshot, price)):
        tool, tool_input = "simulate_purchase", {
            "prices": [decimal_text(price)], "goal": None, "needed_by": None,
        }  # fmt: skip
        facts = affordability_facts(assessment.answer, assessment.money)
        text = (
            # Say which price we read, in case the question meant something else.
            fill_in("For {price}: " + affordability_text(assessment.answer), facts)
            + " This looks at the purchase only, not at the date of any goal."
        )
        verdict = assessment.answer.verdict
    else:
        tool, tool_input, verdict = "get_safe_to_spend", {}, None
        text = ""
    result = tools.run(tool, tool_input)
    if not text:
        said = {fact.id: fact_text(fact) for section in result.sections for fact in section.facts}
        until = (
            f"until your next payday on {said['next_payday']}"
            if "next_payday" in said
            else f"for the next 30 days, until {said['through']}"
        )
        text = (
            f"You have {said['safe_to_spend']} safe to spend {until}."
            if "safe_to_spend" in said
            else f"You are {said['short_now']} short {until}, so nothing is free to spend."
        ) + " To check a purchase, include its price, such as $249."
    return Reply(ReplyStatus.ANSWERED, text, verdict, [Step(tool, result)], why)
