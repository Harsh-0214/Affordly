from typing import Any

from httpx import AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession


async def wishes(client: AsyncClient) -> dict[str, Any]:
    body: dict[str, Any] = (await client.get("/api/wishes")).json()
    return body


async def test_sleep_on_it_then_decide(
    alice: AsyncClient, bob: AsyncClient, db: AsyncSession
) -> None:
    for name, cents in (("Boots", 180_00), ("Mug", 20_00)):
        body = {"name": name, "price_cents": cents}
        assert (await alice.post("/api/wishes", json=body)).status_code == 204
    waiting = (await wishes(alice))["waiting"]
    assert [(w["name"], w["days_left"]) for w in waiting] == [("Mug", 2), ("Boots", 7)]
    assert (await wishes(bob))["waiting"] == []

    await db.execute(text("UPDATE wish SET ready_on = ready_on - 9"))
    await db.commit()
    [_, boots] = (await wishes(alice))["waiting"]
    assert boots["days_left"] == 0

    path = f"/api/wishes/{boots['id']}"
    skip = {"decision": "skipped"}
    assert (await bob.post(f"{path}/decision", json=skip)).status_code == 404
    assert (await alice.post(f"{path}/decision", json=skip)).status_code == 204
    after = await wishes(alice)
    assert (after["skipped_count"], after["skipped_cents"]) == (1, 180_00)
    assert len(after["waiting"]) == 1

    await alice.post(f"{path}/decision", json={"decision": None})
    assert (await wishes(alice))["skipped_count"] == 0
    assert (await bob.delete(path)).status_code == 404
    assert (await alice.delete(path)).status_code == 204
    assert [w["name"] for w in (await wishes(alice))["waiting"]] == ["Mug"]


async def test_a_wish_needs_a_name_and_a_price(alice: AsyncClient) -> None:
    for bad in ({"name": "", "price_cents": 5}, {"name": "Mug", "price_cents": 0}):
        assert (await alice.post("/api/wishes", json=bad)).status_code == 422
