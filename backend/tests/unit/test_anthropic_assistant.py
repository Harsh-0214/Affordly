"""The real client against a local stand-in for the API. No key, no cost, no network."""

import json
from collections.abc import AsyncIterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
from typing import Any, get_args

import pytest

from affordly.ai.anthropic_assistant import AnthropicAssistant, SpendingChoice
from affordly.ai.assistant import AssistantFailed, Draft, ExplainRequest, Topic
from affordly.domain.categories import NOT_SPENDING, Category
from affordly.domain.facts import Fact, FactKind


class FakeApi:
    def __init__(self) -> None:
        self.requests: list[dict[str, Any]] = []
        self.status = 200
        self.stop_reason = "end_turn"
        self.text = json.dumps({"verdict": "no", "text": "It costs {price}."})
        api = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self) -> None:
                size = int(self.headers["Content-Length"])
                api.requests.append(json.loads(self.rfile.read(size)))
                body = json.dumps(api.reply()).encode()
                self.send_response(api.status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, format: str, *args: object) -> None:
                pass

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        Thread(target=self.server.serve_forever, daemon=True).start()

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self.server.server_port}"

    def reply(self) -> dict[str, Any]:
        if self.status != 200:
            return {"type": "error", "error": {"type": "api_error", "message": "no"}}
        return {
            "id": "msg_1",
            "type": "message",
            "role": "assistant",
            "model": "test-model",
            "content": [{"type": "text", "text": self.text}],
            "stop_reason": self.stop_reason,
            "stop_sequence": None,
            "usage": {"input_tokens": 1, "output_tokens": 1},
        }


@pytest.fixture
async def api() -> AsyncIterator[FakeApi]:
    fake = FakeApi()
    yield fake
    fake.server.shutdown()
    fake.server.server_close()


REQUEST = ExplainRequest(
    Topic.AFFORDABILITY,
    "no",
    [
        Fact("price", FactKind.MONEY, 90_005, "price of the item"),
        Fact("goal", FactKind.TEXT, "Secret surgery fund", "name of the goal"),
    ],
)


def assistant(api: FakeApi) -> AnthropicAssistant:
    return AnthropicAssistant("test-key", "test-model", base_url=api.url)


async def test_explain_sends_facts_but_not_names_people_typed(api: FakeApi) -> None:
    assert await assistant(api).explain(REQUEST) == Draft("no", "It costs {price}.")
    [sent] = api.requests
    assert sent["model"] == "test-model"
    assert sent["output_config"]["format"]["type"] == "json_schema"
    assert json.loads(sent["messages"][0]["content"]) == {
        "topic": "affordability",
        "verdict": "no",
        "facts": [
            {"id": "price", "meaning": "price of the item", "value": "900.05 CAD"},
            {"id": "goal", "meaning": "name of the goal"},
        ],
    }


async def test_sorting_sends_only_merchant_names(api: FakeApi) -> None:
    api.text = json.dumps({"choices": [{"id": 0, "category": "dining"}]})
    assert await assistant(api).sort_merchants(["BLUE HERON"]) == {0: "dining"}
    content = json.loads(api.requests[0]["messages"][0]["content"])
    assert content == [{"id": 0, "merchant": "BLUE HERON"}]


@pytest.mark.parametrize("text", ["", "not json", '{"verdict": "no"}', '{"verdict": "no", "te'])
async def test_unreadable_answers_fail_cleanly(api: FakeApi, text: str) -> None:
    api.text = text
    with pytest.raises(AssistantFailed):
        await assistant(api).explain(REQUEST)


@pytest.mark.parametrize("reason", ["refusal", "max_tokens", "schema_enforcement_failed"])
async def test_other_stop_reasons_fail_cleanly(api: FakeApi, reason: str) -> None:
    api.stop_reason = reason
    with pytest.raises(AssistantFailed):
        await assistant(api).explain(REQUEST)


@pytest.mark.parametrize("status", [400, 401, 404])
async def test_api_errors_fail_cleanly(api: FakeApi, status: int) -> None:
    api.status = status
    with pytest.raises(AssistantFailed):
        await assistant(api).explain(REQUEST)


async def test_an_unreachable_api_fails_cleanly(api: FakeApi) -> None:
    api.server.shutdown()
    api.server.server_close()
    with pytest.raises(AssistantFailed):
        await assistant(api).explain(REQUEST)


def test_the_schema_offers_every_spending_category_but_bank_fees() -> None:
    offered = set(get_args(SpendingChoice.__value__))
    left_out = NOT_SPENDING | {Category.UNCATEGORIZED, Category.FEES}
    assert offered == {str(c) for c in set(Category) - left_out} | {"unsure"}
