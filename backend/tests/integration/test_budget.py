from httpx import AsyncClient

from tests.integration.test_imports import request


async def test_profile_changes_only_what_was_sent(alice: AsyncClient, bob: AsyncClient) -> None:
    empty = (await alice.get("/api/profile")).json()
    assert set(empty.values()) == {None}
    await alice.patch("/api/profile", json={"pay_cents": 200_000, "pay_frequency": "biweekly"})
    saved = (await alice.patch("/api/profile", json={"cash_cents": 50_000})).json()
    assert saved["pay_cents"] == 200_000
    assert saved["monthly_income_cents"] == 433_333
    assert saved["cash_updated_on"] is not None
    assert (await bob.get("/api/profile")).json() == empty


async def test_profile_rejects_impossible_values(alice: AsyncClient) -> None:
    response = await alice.patch("/api/profile", json={"pay_cents": -5, "pay_frequency": "daily"})
    assert response.status_code == 422
    assert set(response.json()["error"]["fields"]) == {"pay_cents", "pay_frequency"}


async def test_budget_needs_spending_first(alice: AsyncClient) -> None:
    assert (await alice.get("/api/budget")).json() == {"budget": None}


async def test_targets_can_be_changed_and_reset(alice: AsyncClient, bob: AsyncClient) -> None:
    for client in (alice, bob):
        await client.post("/api/imports", json=request())
    before = (await alice.get("/api/budget")).json()["budget"]
    line = before["lines"][0]
    path = f"/api/budget/targets/{line['category']}"

    assert (await alice.put(path, json={"target_cents": 12_300})).status_code == 204
    changed = (await alice.get("/api/budget")).json()["budget"]
    assert (line["category"], 12_300, True) in [
        (x["category"], x["target_cents"], x["is_custom"]) for x in changed["lines"]
    ]
    assert (await bob.get("/api/budget")).json()["budget"] == before

    assert (await bob.delete(path)).status_code == 204
    assert (await alice.get("/api/budget")).json()["budget"] == changed
    await alice.delete(path)
    assert (await alice.get("/api/budget")).json()["budget"] == before


async def test_money_in_cannot_have_a_target(alice: AsyncClient) -> None:
    response = await alice.put("/api/budget/targets/income", json={"target_cents": 1})
    assert response.json()["error"]["code"] == "not_spending"


async def test_demo_budget_fits_the_demo_pay(client: AsyncClient) -> None:
    await client.post("/api/demo", json={})
    budget = (await client.get("/api/budget")).json()["budget"]
    assert budget["left_over_cents"] > 0
    assert budget["total_target_cents"] == sum(x["target_cents"] for x in budget["lines"])
