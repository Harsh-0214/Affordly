"""A stand-in for the Anthropic client that plays back a script and records what it was sent."""

import copy
import json
from typing import Any, cast

from anthropic import AsyncAnthropic
from anthropic.types import Message

from affordly.ai.agent import Agent


def message(stop_reason: str, content: list[dict[str, Any]], tokens: int = 10) -> Message:
    return Message.model_validate(
        {
            "id": "msg_1",
            "type": "message",
            "role": "assistant",
            "model": "scripted",
            "content": content,
            "stop_reason": stop_reason,
            "stop_sequence": None,
            "usage": {"input_tokens": tokens, "output_tokens": tokens},
        }
    )


def use(*calls: tuple[str, object]) -> Message:
    return message(
        "tool_use",
        [
            {"type": "thinking", "thinking": "", "signature": "sealed"},
            *(
                {"type": "tool_use", "id": f"toolu_{n}", "name": name, "input": tool_input}
                for n, (name, tool_input) in enumerate(calls)
            ),
        ],
    )


def buy(price: str, goal: str | None = None, needed_by: str | None = None) -> Message:
    return use(("simulate_purchase", {"prices": [price], "goal": goal, "needed_by": needed_by}))


def say(text: str, verdict: str = "none", kind: str = "answer") -> Message:
    output = json.dumps({"kind": kind, "verdict": verdict, "text": text})
    return message("end_turn", [{"type": "text", "text": output}])


class Script:
    def __init__(self, *replies: Message | Exception) -> None:
        self.replies = list(replies)
        self.requests: list[dict[str, Any]] = []
        self.messages = self

    async def create(self, **request: Any) -> Message:  # noqa: ANN401
        self.requests.append(copy.deepcopy(request))
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return reply

    @property
    def agent(self) -> Agent:
        return Agent(cast(AsyncAnthropic, self), "scripted")

    def results(self, request: int) -> list[dict[str, Any]]:
        """The tool results at the end of one request."""
        return list(self.requests[request]["messages"][-1]["content"])
