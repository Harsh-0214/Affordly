from datetime import date, timedelta

from httpx import AsyncClient

from tests.integration.test_imports import request

TODAY = date.today()  # noqa: DTZ011


def statement() -> str:
    rows = [f"{TODAY - timedelta(days=n)},UBER EATS,-30.00" for n in range(1, 60, 6)]
    return "\n".join(["Date,Description,Amount", *rows]) + "\n"


async def review(client: AsyncClient) -> dict[str, list[dict[str, object]]]:
    found: dict[str, list[dict[str, object]]] = (await client.get("/api/worth-it")).json()["review"]
    return found


async def test_nothing_to_review_without_statements(alice: AsyncClient) -> None:
    assert (await alice.get("/api/worth-it")).json() == {"review": None}
    upcoming = (await alice.get("/api/upcoming")).json()
    assert (upcoming["bills"], upcoming["safe"]) == ([], None)
    assert "spending" in upcoming["missing"]


async def test_opinions_move_a_shop_and_can_be_undone(alice: AsyncClient, bob: AsyncClient) -> None:
    for client in (alice, bob):
        await client.post("/api/imports", json=request(statement()))
    before = await review(alice)
    assert [leak["merchant"] for leak in before["waste"]] == ["UBER EATS"]

    path = "/api/worth-it/opinions"
    await alice.put(path, json={"merchant": "UBER EATS", "opinion": "cut"})
    after = await review(alice)
    assert after["waste"] == []
    [cutting] = after["cutting"]
    assert cutting["before_cents"] == before["waste_cents"]
    assert cutting["saved_cents"] is None

    await alice.put(path, json={"merchant": "UBER EATS", "opinion": "keep"})
    assert [shop["merchant"] for shop in (await review(alice))["kept"]] == ["UBER EATS"]
    assert await review(bob) == before

    await alice.put(path, json={"merchant": "UBER EATS", "opinion": None})
    assert await review(alice) == before


async def test_only_shops_you_use_can_have_an_opinion(alice: AsyncClient) -> None:
    body = {"merchant": "NOWHERE", "opinion": "cut"}
    assert (await alice.put("/api/worth-it/opinions", json=body)).status_code == 404


async def test_the_demo_has_something_on_every_part(client: AsyncClient) -> None:
    await client.post("/api/demo", json={})
    found = await review(client)
    assert {leak["kind"] for leak in found["waste"]} >= {"fees", "delivery"}
    assert {leak["kind"] for leak in found["maybe"]} >= {"subscription", "price_rise"}
    assert found["needs"]
    assert found["boost"]

    upcoming = (await client.get("/api/upcoming")).json()
    assert upcoming["total_cents"] == sum(bill["amount_cents"] for bill in upcoming["bills"])
    # The same figure as "Can I afford this?".
    answer = await client.post("/api/affordability", json={"item": "Pen", "price_cents": 1})
    assert str(upcoming["safe"]["cents"]) in answer.text

    insights = (await client.get("/api/insights/overview")).json()["insights"]
    assert len(insights["history"]) == 6
    assert all(m["kept_cents"] == m["in_cents"] - m["out_cents"] for m in insights["history"])
