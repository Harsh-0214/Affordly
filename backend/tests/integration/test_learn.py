import json
from typing import Any

import pytest
from anthropic.types import Message
from httpx import AsyncClient

from affordly.config import get_settings
from tests.integration.test_ask import start_demo, with_agent
from tests.scripted import Script, message

TFSA = {"question": "How much can I put in a TFSA for 2027?"}


def teach(text: str = "", kind: str = "answer", lessons: tuple[str, ...] = ()) -> Message:
    output = json.dumps({"kind": kind, "text": text, "lessons": list(lessons)})
    return message("end_turn", [{"type": "text", "text": output}])


async def ask(client: AsyncClient, body: dict[str, Any] = TFSA) -> dict[str, Any]:
    response = await client.post("/api/learn/chat", json=body)
    assert response.status_code == 200, response.text
    reply: dict[str, Any] = response.json()
    return reply


async def test_lessons_and_tips_are_served(client: AsyncClient) -> None:
    assert (await client.get("/api/learn")).status_code == 401
    assert (await client.post("/api/learn/chat", json=TFSA)).status_code == 401
    await start_demo(client)
    learn = (await client.get("/api/learn")).json()
    assert {"tfsa", "fhsa", "rrsp", "mortgages", "tax-basics"} <= {
        x["id"] for x in learn["lessons"]
    }
    assert len(learn["tips"]) == 3
    assert "words" not in learn["lessons"][0]


async def test_an_answer_from_claude(client: AsyncClient) -> None:
    await start_demo(client)
    script = Script(teach("You get $7,500.\n\nEnjoy it.", lessons=("tfsa", "nope", "tfsa")))
    with_agent(client, script.agent)
    earlier = [{"question": "Hi, what is a TFSA?", "answer": "An account.\n\nA good one."}]
    reply = await ask(client, TFSA | {"earlier": earlier})
    assert reply == {
        "status": "answered",
        "text": "You get $7,500.\n\nEnjoy it.",
        "lessons": [{"id": "tfsa", "title": "TFSA"}],
        "unchecked": [],
        "why_built_in": None,
    }
    [sent] = script.requests
    content = json.loads(sent["messages"][0]["content"])
    assert content["question"] == TFSA["question"]
    assert content["earlier"] == earlier
    # Nothing about the person's own money, and nothing personal in the part that is cached.
    assert set(content) == {"today", "earlier", "question"}
    assert TFSA["question"] not in sent["system"][0]["text"]
    assert "$116,500" in sent["system"][0]["text"]


async def test_figures_we_have_not_checked_are_pointed_out(client: AsyncClient) -> None:
    await start_demo(client)
    script = Script(teach("On $61,234 you may get $987 back, or 42%. The TFSA limit is $7,500."))
    with_agent(client, script.agent)
    earlier = [{"question": "Hello", "answer": "You may get $987 back."}]
    reply = await ask(client, {"question": "I earn $61,234. What now?", "earlier": earlier})
    # What the person said is theirs. What an earlier answer said is not proof.
    assert reply["unchecked"] == ["$987", "42%"]


@pytest.mark.parametrize(
    ("kind", "says"), [("own_money", "Ask Affordly can"), ("off_topic", "only know about money")]
)
async def test_other_questions_get_our_own_words(client: AsyncClient, kind: str, says: str) -> None:
    await start_demo(client)
    with_agent(client, Script(teach("Something odd", kind)).agent)
    reply = await ask(client)
    assert reply["status"] == kind
    assert says in reply["text"]


@pytest.mark.parametrize(
    "bad",
    [
        message("refusal", []),
        message("max_tokens", [{"type": "text", "text": '{"kind": "ans'}]),
        message("end_turn", [{"type": "text", "text": "not json"}]),
        teach(""),
        teach("word " * 600),
        teach("Send your details to www.example.com for help."),
        RuntimeError,
    ],
)
async def test_a_bad_answer_becomes_a_lesson(client: AsyncClient, bad: Any) -> None:  # noqa: ANN401
    await start_demo(client)
    if bad is RuntimeError:
        with_agent(client, Script(*[message("schema_enforcement_failed", [])] * 2).agent)
    else:
        with_agent(client, Script(bad).agent)
    reply = await ask(client)
    assert reply["why_built_in"] == "ai_failed"
    assert "$7,500" in reply["text"]
    assert reply["lessons"] == [{"id": "tfsa", "title": "TFSA"}]


async def test_a_broken_reply_is_asked_for_once_more(client: AsyncClient) -> None:
    await start_demo(client)
    with_agent(client, Script(message("schema_enforcement_failed", []), teach("Fine.")).agent)
    assert (await ask(client))["text"] == "Fine."


async def test_it_still_helps_without_the_ai(client: AsyncClient) -> None:
    await start_demo(client, ai=False)
    script = Script()
    with_agent(client, script.agent)
    assert (await ask(client))["why_built_in"] == "ai_off"
    assert script.requests == []
    with_agent(client, None)
    assert (await ask(client))["why_built_in"] == "ai_not_set_up"
    lost = await ask(client, {"question": "Best pizza in town?"})
    assert (lost["status"], lost["lessons"]) == ("no_match", [])


async def test_only_ai_answers_count_towards_the_limit(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    await start_demo(client, ai=False)
    monkeypatch.setattr(get_settings(), "rate_limits_enabled", True)
    monkeypatch.setattr(get_settings(), "agent_daily_limit", 1)
    with_agent(client, Script(teach("Fine."), teach("Fine.")).agent)
    for _ in range(3):
        await ask(client)
    await client.patch("/api/me", json={"ai_enabled": True})
    await ask(client)
    assert (await client.post("/api/learn/chat", json=TFSA)).status_code == 429


@pytest.mark.parametrize(
    "body",
    [
        {"question": "hi"},
        {"question": "x" * 501},
        {"question": "one\ntwo"},
        {"question": "fine here", "earlier": [{"question": "a", "answer": "b"}] * 7},
        {"question": "fine here", "earlier": [{"question": "a", "answer": "b" * 2001}]},
    ],
)
async def test_odd_input_is_refused(client: AsyncClient, body: dict[str, Any]) -> None:
    await start_demo(client)
    assert (await client.post("/api/learn/chat", json=body)).status_code == 422
