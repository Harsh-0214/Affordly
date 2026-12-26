"""One command for the evals.

    python -m evals --fake                       # no key, no cost: tests the harness, not Claude
    python -m evals --estimate                   # what a real run may cost, worked out offline
    python -m evals --label baseline --spend 3   # a real run, which stops at $3

Add `--held-back` to run the ten held-back cases instead of the other thirty.
"""

import argparse
import asyncio
import hashlib
import json
import os
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, cast

from anthropic import AsyncAnthropic

from affordly.ai.agent import SYSTEM_PROMPT, Agent
from affordly.ai.fake import fake_agent
from affordly.services.agent_tools import TOOL_DEFINITIONS
from evals.cases import CASES, Case
from evals.grade import PRICES, Mark, as_rows, run_case, summary

RESULTS = Path(__file__).parent / "results"
AT_ONCE = 4
MODEL = "claude-opus-5-6"

# Guesses for the estimate. A real run reports what was used.
CHARS_PER_TOKEN = 3.0
OUTPUT_TOKENS_PER_CALL = (250, 900)


def say(line: str = "") -> None:
    sys.stdout.write(line + "\n")


async def run_all(agent: Agent, cases: list[Case], limit: float) -> tuple[list[Mark], float]:
    """Stops starting new cases once the spending limit is reached."""
    gate = asyncio.Semaphore(AT_ONCE)
    spent = 0.0
    marks: list[Mark] = []

    async def one(case: Case) -> None:
        nonlocal spent
        async with gate:
            if spent >= limit:
                return
            mark, cost = await run_case(agent, case)
            spent += cost
            marks.append(mark)

    await asyncio.gather(*(one(case) for case in cases))
    order = [case.id for case in cases]
    return sorted(marks, key=lambda mark: order.index(mark.id)), spent


def report(marks: list[Mark], totals: dict[str, object]) -> None:
    say(f"{'case':<10}{'expected':<13}{'got':<22}{'verdict':<9}{'tools':<7}{'refused':<9}seconds")
    for m in marks:
        right = ["ok" if good else "WRONG" for good in (m.right_verdict, m.right_tools)]
        say(
            f"{m.id:<10}{m.expected:<13}{m.got:<22}{right[0]:<9}{right[1]:<7}"
            f"{len(m.drafts_refused):<9}{m.seconds}"
        )
    say()
    for name, value in totals.items():
        say(f"{name.replace('_', ' '):<28}{value}")


async def estimate(cases: list[Case], model: str) -> None:
    """Runs the fake client and counts the characters that a real run would send."""
    sizes: list[int] = []
    agent = fake_agent()
    create = agent.client.messages.create
    fixed = len(SYSTEM_PROMPT) + len(json.dumps(TOOL_DEFINITIONS))

    class Counting:
        async def create(self, *, messages: list[dict[str, Any]], **rest: Any) -> Any:  # noqa: ANN401
            sizes.append(fixed + len(json.dumps(messages, default=lambda m: m.model_dump())))
            return await cast(Any, create)(messages=messages, **rest)

    class Client:
        messages = Counting()

    await run_all(Agent(cast(AsyncAnthropic, Client()), "fake"), cases, float("inf"))
    fresh, _, _, output = PRICES[model]
    tokens = sum(sizes) / CHARS_PER_TOKEN
    low, high = (
        (tokens * fresh + len(sizes) * out * output) / 1_000_000 for out in OUTPUT_TOKENS_PER_CALL
    )
    # Claude may need more steps than the fake, so the high end allows half as many again.
    say(f"{len(cases)} cases, about {len(sizes)} calls and {tokens:,.0f} input tokens on {model}")
    say(f"Estimate: ${low:.2f} to ${high * 1.5:.2f}, without savings from the cache")


def _commit() -> str:
    done = subprocess.run(
        ["git", "describe", "--always", "--dirty"],  # noqa: S607
        capture_output=True, text=True, check=False, cwd=Path(__file__).parent,
    )  # fmt: skip
    return done.stdout.strip()


async def main() -> int:
    parser = argparse.ArgumentParser(prog="python -m evals")
    parser.add_argument("--fake", action="store_true", help="use the fake client")
    parser.add_argument("--estimate", action="store_true", help="work out the cost, offline")
    parser.add_argument("--held-back", action="store_true", help="run the ten held-back cases")
    parser.add_argument("--label", help="name for the saved results, such as baseline")
    parser.add_argument("--spend", type=float, help="most dollars to spend on a real run")
    parser.add_argument("--model", default=os.environ.get("ANTHROPIC_MODEL") or MODEL)
    options = parser.parse_args()
    cases = [case for case in CASES if case.held_back == options.held_back]

    if options.estimate:
        await estimate(cases, options.model)
        return 0
    if options.fake:
        marks, cost = await run_all(fake_agent(), cases, float("inf"))
        report(marks, summary(marks, cost))
        say("\nThis was the fake client. It says nothing about how good Claude is.")
        return 0

    if not options.label or not options.spend:
        parser.error("a real run costs money: give --label and --spend, or use --fake")
    if options.model not in PRICES:
        parser.error(f"add the price of {options.model} to evals/grade.py first")
    path = RESULTS / f"{options.label}-{'held-back' if options.held_back else 'tuning'}.json"
    if path.exists():
        parser.error(f"{path.name} exists. Results are never replaced, so pick a new label.")
    client = AsyncAnthropic(timeout=25.0, max_retries=1)
    marks, cost = await run_all(Agent(client, options.model), cases, options.spend)
    if not marks or not any(mark.calls for mark in marks):
        say("No call reached Claude, so nothing was saved. Check the API key.")
        return 1
    totals = summary(marks, cost)
    report(marks, totals)
    RESULTS.mkdir(exist_ok=True)
    saved = {
        "label": options.label,
        "ran_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "model": options.model,
        "commit": _commit(),
        "prompt": hashlib.sha256(
            (SYSTEM_PROMPT + json.dumps(TOOL_DEFINITIONS)).encode()
        ).hexdigest()[:12],
        "cases_not_run": len(cases) - len(marks),
        "totals": totals,
        "cases": as_rows(marks),
    }
    path.write_text(json.dumps(saved, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    say(f"\nSaved to {path}")
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
