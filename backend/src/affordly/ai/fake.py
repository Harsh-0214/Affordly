"""A predictable stand-in, so tests and local work need no key and cost nothing."""

import json
import re
from collections.abc import Sequence
from typing import Any, cast

from anthropic import AsyncAnthropic
from anthropic.types import Message

from affordly.ai.agent import Agent
from affordly.ai.assistant import Draft, ExplainRequest
from affordly.domain.categories import Category


class FakeAssistant:
    async def explain(self, request: ExplainRequest) -> Draft:
        first, second = request.facts[0], request.facts[1]
        return Draft(
            verdict=request.verdict,
            text=(
                f"Think of it this way. The {first.meaning} is {{{first.id}}},"
                f" and the {second.meaning} is {{{second.id}}}."
            ),
        )

    async def sort_merchants(self, merchants: Sequence[str]) -> dict[int, str]:
        return {index: Category.SHOPPING for index, _ in enumerate(merchants)}


class _FakeMessages:
    """Follows a few simple rules in place of Claude, but goes through the real loop."""

    async def create(self, *, messages: list[dict[str, Any]], **_: object) -> Message:
        asked = json.loads(messages[0]["content"])
        question = asked["question"].lower()
        if "earlier" in asked:
            return self._teach(question)
        prices = [asked["price"]] if "price" in asked else re.findall(r"\$[\d,.]*\d", question)
        results = [
            [{"verdict": "none"}] if block["is_error"] else json.loads(block["content"])
            for message in messages
            if message["role"] == "user" and isinstance(message["content"], list)
            for block in message["content"]
        ]
        wants_goal = "trip" in question or "goal" in question
        if "weather" in question:
            return self._say("off_topic", "none", "")
        if not prices and re.search(r"\b(buy|afford|get)\b", question):
            return self._say("needs_price", "none", "")
        if not prices:
            if not results:
                return self._use("get_goals" if wants_goal else "get_safe_to_spend", {})
            return self._say("answer", "none", self._list(results[0][0]))
        if wants_goal and not results:
            return self._use("get_goals", {})
        if len(results) < 1 + wants_goal:
            goals = results[0] if wants_goal else []
            goal = next((g["id"] for g in goals if "trip" in g.get("name", "").lower()), None)
            return self._use(
                "simulate_purchase",
                {"prices": prices, "goal": goal, "needed_by": None},
            )
        return self._say("answer", results[-1][0]["verdict"], self._list(results[-1][0]))

    def _teach(self, question: str) -> Message:
        """The Learn chat, which has no tools."""
        if "weather" in question:
            output = {"kind": "off_topic", "text": "", "lessons": []}
        elif "can i afford" in question:
            output = {"kind": "own_money", "text": "", "lessons": []}
        else:
            text = "This is a test answer. TFSA room for 2027 is $7,500.\n\nThe rest is $123.45."
            output = {"kind": "answer", "text": text, "lessons": ["tfsa", "made-up"]}
        return self._message("end_turn", [{"type": "text", "text": json.dumps(output)}])

    @staticmethod
    def _list(facts: dict[str, str]) -> str:
        shown = [
            f"{name.replace('_', ' ')} is {value}"
            for name, value in facts.items()
            if name not in {"verdict", "name", "id", "status"}
        ]
        return f"This is a test answer. Your {', your '.join(shown[:3])}."

    def _say(self, kind: str, verdict: str, text: str) -> Message:
        output = json.dumps({"kind": kind, "verdict": verdict, "text": text})
        return self._message("end_turn", [{"type": "text", "text": output}])

    def _use(self, tool: str, tool_input: dict[str, object]) -> Message:
        call: dict[str, object] = {
            "type": "tool_use",
            "id": f"toolu_{tool}",
            "name": tool,
            "input": tool_input,
        }
        return self._message("tool_use", [call])

    @staticmethod
    def _message(stop_reason: str, content: list[dict[str, object]]) -> Message:
        return Message.model_validate(
            {
                "id": "msg_fake",
                "type": "message",
                "role": "assistant",
                "model": "fake",
                "content": content,
                "stop_reason": stop_reason,
                "stop_sequence": None,
                "usage": {"input_tokens": 0, "output_tokens": 0},
            }
        )


class _FakeClient:
    messages = _FakeMessages()


def fake_agent() -> Agent:
    return Agent(cast(AsyncAnthropic, _FakeClient()), "fake")
