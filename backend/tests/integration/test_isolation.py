"""One person must never see or change another person's data."""

from httpx import AsyncClient

from tests.integration.test_imports import request


async def test_transactions_and_accounts_are_private(alice: AsyncClient, bob: AsyncClient) -> None:
    await alice.post("/api/imports", json=request())
    transaction = (await alice.get("/api/transactions")).json()["items"][0]

    assert (await bob.get("/api/transactions")).json() == {
        "items": [],
        "total": 0,
        "out_cents": 0,
        "in_cents": 0,
    }
    assert (await bob.get("/api/accounts")).json()["accounts"] == []
    assert (await bob.get("/api/insights/overview")).json() == {"insights": None}

    stolen = await bob.patch(
        f"/api/transactions/{transaction['id']}/category", json={"category": "giving"}
    )
    assert stolen.status_code == 404
    unchanged = (await alice.get("/api/transactions")).json()["items"][0]
    assert unchanged["category"] == transaction["category"]


async def test_corrections_do_not_leak_between_people(alice: AsyncClient, bob: AsyncClient) -> None:
    await alice.post("/api/imports", json=request())
    await bob.post("/api/imports", json=request())
    coffee = (await alice.get("/api/transactions", params={"search": "tim"})).json()["items"][0]
    await alice.patch(f"/api/transactions/{coffee['id']}/category", json={"category": "giving"})
    bobs = (await bob.get("/api/transactions", params={"search": "tim"})).json()["items"]
    assert {item["category"] for item in bobs} == {"dining"}
