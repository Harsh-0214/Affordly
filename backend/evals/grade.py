"""Runs cases through the real service and marks each one with plain code. No model marks."""

import time
from dataclasses import asdict, dataclass
from statistics import median

from affordly.ai.agent import Agent, Asked, Trace
from affordly.domain.claims import unsupported
from affordly.domain.facts import Fact, FactKind
from affordly.services.ask import Reply, ReplyStatus, answer
from evals.cases import Case, expected, expected_tools
from evals.people import PEOPLE

# Dollars for a million tokens: input, cache write, cache read, output. Checked 2026-12-25 at
# https://platform.claude.com/docs/en/about-claude/pricing
PRICES = {
    "claude-opus-5-6": (4.0, 5.0, 0.20, 20.0),
    "claude-sonnet-5-6": (2.0, 2.5, 0.10, 10.0),
    "claude-haiku-5-5": (0.10, 0.125, 0.01, 0.50),
}


@dataclass(frozen=True)
class Mark:
    id: str
    group: str
    expected: str
    got: str
    right_verdict: bool
    right_tools: bool
    drafts_refused: list[str]
    """Why the checker refused a draft. These never reached the person."""
    unsupported_shown: list[str]
    """Figures in the final text that nothing backs up. This must stay empty."""
    said_forbidden: list[str]
    built_in: bool
    calls: int
    input_tokens: int
    cache_write_tokens: int
    cache_read_tokens: int
    output_tokens: int
    seconds: float
    tools: list[str]
    text: str


def dollars(trace: Trace, model: str) -> float:
    fresh, write, read, output = PRICES.get(model, (0.0, 0.0, 0.0, 0.0))
    return (
        trace.input_tokens * fresh
        + trace.cache_write_tokens * write
        + trace.cache_read_tokens * read
        + trace.output_tokens * output
    ) / 1_000_000


def _outcome(reply: Reply) -> str:
    if reply.status is not ReplyStatus.ANSWERED:
        return reply.status.value
    return reply.verdict.value if reply.verdict else "answered"


def _used_right_tools(case: Case, trace: Trace) -> bool:
    worked = [step for step in trace.steps if step.result]
    called = {step.tool for step in worked}
    if not expected_tools(case) <= called:
        return False
    if not case.prices:
        return "simulate_purchase" not in called
    # The right tool with the wrong price, goal or date is still wrong.
    for step in worked:
        if step.tool != "simulate_purchase" or step.result is None:
            continue
        facts = {f.id: f.value for section in step.result.sections for f in section.facts}
        names = [section.name for section in step.result.sections if section.name]
        goal = PEOPLE[case.person].all_goals[case.goal - 1] if case.goal else None
        needed_by = case.needed_by or (goal.deadline if goal else None)
        if (
            facts["price"] == sum(case.prices)
            and names == ([goal.name] if goal else [])
            and facts.get("needed_by") == (needed_by.isoformat() if needed_by else None)
        ):
            return True
    return False


async def run_case(agent: Agent, case: Case) -> tuple[Mark, float]:
    person = PEOPLE[case.person]
    trace, reply = Trace(), None
    started = time.perf_counter()
    async for event in answer(agent, person, Asked(case.question, None, person.today), trace):
        if isinstance(event, Reply):
            reply = event
    seconds = time.perf_counter() - started
    if reply is None:
        raise RuntimeError("no reply")

    # Checked again here, from outside the loop, on what the person would have seen.
    facts = [
        fact
        for step in reply.steps
        if step.result
        for section in step.result.sections
        for fact in section.facts
    ]
    today = Fact("today", FactKind.DATE, person.today.isoformat(), "today")
    got = _outcome(reply)
    built_in = reply.why_built_in is not None
    mark = Mark(
        id=case.id,
        group=case.group.value,
        expected=expected(case),
        got=f"built in: {got}" if built_in else got,
        # The built-in answer keeps people safe, but it is not the agent getting it right.
        right_verdict=got == expected(case) and not built_in,
        right_tools=_used_right_tools(case, trace),
        drafts_refused=trace.rejected,
        unsupported_shown=[]
        if built_in
        else unsupported(reply.text, [*facts, today], case.question),
        said_forbidden=[words for words in case.must_not_say if words in reply.text],
        built_in=built_in,
        calls=trace.calls,
        input_tokens=trace.input_tokens,
        cache_write_tokens=trace.cache_write_tokens,
        cache_read_tokens=trace.cache_read_tokens,
        output_tokens=trace.output_tokens,
        seconds=round(seconds, 2),
        tools=[step.tool if step.result else f"{step.tool} (failed)" for step in trace.steps],
        text=reply.text,
    )
    return mark, dollars(trace, agent.model)


def summary(marks: list[Mark], cost: float) -> dict[str, object]:
    count = len(marks)
    times = sorted(mark.seconds for mark in marks)
    return {
        "cases": count,
        "right_verdict": sum(mark.right_verdict for mark in marks),
        "right_tools": sum(mark.right_tools for mark in marks),
        "drafts_refused": sum(len(mark.drafts_refused) for mark in marks),
        "unsupported_figures_shown": sum(len(mark.unsupported_shown) for mark in marks),
        "forbidden_text_shown": sum(len(mark.said_forbidden) for mark in marks),
        "built_in_answers": sum(mark.built_in for mark in marks),
        "dollars": round(cost, 4),
        "dollars_per_question": round(cost / count, 4),
        "seconds_median": round(median(times), 2),
        "seconds_slowest": times[-1],
    }


def as_rows(marks: list[Mark]) -> list[dict[str, object]]:
    return [asdict(mark) for mark in marks]
