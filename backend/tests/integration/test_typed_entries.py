"""Entries typed by hand, and how they meet the statement that arrives later."""

from datetime import UTC, datetime, timedelta

import pytest
from httpx import AsyncClient

from tests.integration.test_imports import request


async def account_id(client: AsyncClient) -> str:
    accounts = (await client.get("/api/accounts")).json()["accounts"]
    return str(accounts[0]["id"])


async def chequing(client: AsyncClient) -> str:
    await client.post(
        "/api/accounts", json={"name": "Chequing", "kind": "chequing", "balance_cents": 100_000}
    )
    return await account_id(client)


def coffee(account: str, **changes: object) -> dict[str, object]:
    return {
        "account_id": account,
        "posted_on": "2026-02-01",
        "description": "TIM HORTONS",
        "amount_cents": -450,
        **changes,
    }


async def test_add_edit_and_remove(alice: AsyncClient) -> None:
    account = await chequing(alice)
    added = await alice.post("/api/transactions", json=coffee(account))
    assert added.status_code == 201
    entry = added.json()
    assert (entry["category"], entry["is_manual"]) == ("dining", True)

    path = f"/api/transactions/{entry['id']}"
    edited = await alice.put(path, json=coffee(account, amount_cents=-900, category="giving"))
    assert (edited.json()["amount_cents"], edited.json()["category"]) == (-900, "giving")
    assert (await alice.delete(path)).status_code == 204
    assert (await alice.delete(path)).status_code == 404


async def test_the_bank_row_replaces_the_typed_one_and_keeps_its_category(
    alice: AsyncClient,
) -> None:
    account = await chequing(alice)
    await alice.post("/api/transactions", json=coffee(account, category="giving"))
    summary = (await alice.post("/api/imports", json=request())).json()
    assert (summary["added"], summary["replaced"]) == (5, 1)
    found = (await alice.get("/api/transactions", params={"month": "2026-02"})).json()["items"]
    assert [(item["category"], item["is_manual"]) for item in found] == [("giving", False)]

    await alice.post("/api/transactions", json=coffee(account))
    again = (await alice.post("/api/imports", json=request())).json()
    assert (again["added"], again["replaced"]) == (0, 0), "old rows must not swallow new entries"


@pytest.mark.parametrize("change", [{"amount_cents": 0}, {"description": " "}, {"posted_on": "x"}])
async def test_bad_entries_are_refused(alice: AsyncClient, change: dict[str, object]) -> None:
    body = coffee(await chequing(alice), **change)
    assert (await alice.post("/api/transactions", json=body)).status_code == 422


async def test_the_future_is_refused(alice: AsyncClient) -> None:
    later = (datetime.now(UTC).date() + timedelta(days=3)).isoformat()
    body = coffee(await chequing(alice), posted_on=later)
    assert (await alice.post("/api/transactions", json=body)).status_code == 422


async def test_bank_rows_cannot_be_edited_and_strangers_get_nothing(
    alice: AsyncClient, bob: AsyncClient
) -> None:
    await alice.post("/api/imports", json=request())
    account = await account_id(alice)
    row = (await alice.get("/api/transactions")).json()["items"][0]
    path = f"/api/transactions/{row['id']}"
    assert (await alice.put(path, json=coffee(account))).status_code == 404
    assert (await bob.delete(path)).status_code == 404
    assert (await bob.post("/api/transactions", json=coffee(account))).status_code == 404
    assert (await bob.get("/api/transactions/unsorted")).json()["shops"] == []
    assert (await bob.get("/api/insights/months")).json()["months"] == []


async def test_one_answer_sorts_every_branch_of_a_shop(alice: AsyncClient) -> None:
    rows = (
        "Date,Description,Amount\n2026-03-01,KESTREL & CO,-10.00\n"
        "2026-03-02,KESTREL & CO QUEEN ST W,-20.00\n2026-03-03,LUMEN STUDIO,-99.00\n"
    )
    await alice.post("/api/imports", json=request(rows))
    shops = (await alice.get("/api/transactions/unsorted")).json()["shops"]
    assert shops[0]["description"] == "LUMEN STUDIO"
    kestrel = next(shop for shop in shops if shop["description"] == "KESTREL & CO")
    changed = await alice.patch(
        f"/api/transactions/{kestrel['transaction_id']}/category", json={"category": "shopping"}
    )
    assert changed.json() == {"updated": 2, "scope": "shop", "others": 0, "had_rule": False}
    left = (await alice.get("/api/transactions/unsorted")).json()["shops"]
    assert [shop["description"] for shop in left] == ["LUMEN STUDIO"]


async def test_months_and_layout(alice: AsyncClient) -> None:
    await alice.post("/api/imports", json=request())
    grid = (await alice.get("/api/insights/months")).json()
    assert grid["months"] == ["2026-02", "2026-03"]
    assert grid["out_cents"] == [450, 5_550]

    assert (await alice.get("/api/me")).json()["overview_layout"] is None
    saved = await alice.patch("/api/me", json={"overview_layout": ["chart", "safe", "chart"]})
    assert saved.json()["overview_layout"] == ["chart", "safe"]
    assert (await alice.patch("/api/me", json={"overview_layout": ["x"]})).status_code == 422


async def test_the_app_colour_belongs_to_the_account(alice: AsyncClient, bob: AsyncClient) -> None:
    async def colour(client: AsyncClient) -> str | None:
        found: str | None = (await client.get("/api/me")).json()["app_colour"]
        return found

    assert await colour(alice) is None
    for wrong in ("red", "#FF0000", "#ff00001", "url(x)"):
        assert (await alice.patch("/api/me", json={"app_colour": wrong})).status_code == 422
    assert (await alice.patch("/api/me", json={"app_colour": "#ff0000"})).status_code == 200
    await alice.patch("/api/me", json={"ai_enabled": True})
    assert (await colour(alice), await colour(bob)) == ("#ff0000", None)
    await alice.patch("/api/me", json={"app_colour": None})
    assert await colour(alice) is None
