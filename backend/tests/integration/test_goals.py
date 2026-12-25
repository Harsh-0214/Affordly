import uuid

from httpx import AsyncClient

from tests.integration.test_imports import request

TRIP = {"name": " Trip ", "target_cents": 120_000, "saved_cents": 20_000, "monthly_cents": 10_000}


async def test_goal_lifecycle(alice: AsyncClient) -> None:
    assert (await alice.post("/api/goals", json=TRIP)).status_code == 204
    listing = (await alice.get("/api/goals")).json()
    [goal] = listing["goals"]
    assert (goal["name"], goal["percent"], goal["status"]) == ("Trip", 16, "on_track")
    assert listing["monthly_total_cents"] == 10_000
    assert listing["monthly_available_cents"] is None

    path = f"/api/goals/{goal['id']}"
    await alice.post(f"{path}/deposits", json={"amount_cents": 100_000})
    done = (await alice.get("/api/goals")).json()
    assert done["goals"][0]["status"] == "done"
    assert done["monthly_total_cents"] == 0

    await alice.put(path, json={**TRIP, "deadline": "2001-01-01"})
    assert (await alice.get("/api/goals")).json()["goals"][0]["status"] == "overdue"
    assert (await alice.delete(path)).status_code == 204
    assert (await alice.get("/api/goals")).json()["goals"] == []


async def test_goals_are_private(alice: AsyncClient, bob: AsyncClient) -> None:
    await alice.post("/api/goals", json=TRIP)
    before = (await alice.get("/api/goals")).json()
    path = f"/api/goals/{before['goals'][0]['id']}"
    assert (await bob.get("/api/goals")).json()["goals"] == []
    assert (await bob.put(path, json=TRIP)).status_code == 404
    assert (await bob.delete(path)).status_code == 404
    deposit = await bob.post(f"{path}/deposits", json={"amount_cents": 1})
    assert deposit.status_code == 404
    assert (await alice.get("/api/goals")).json() == before


async def test_goal_input_is_checked(alice: AsyncClient) -> None:
    bad = await alice.post("/api/goals", json={"name": "a\u0000b", "target_cents": 0})
    assert set(bad.json()["error"]["fields"]) == {"name", "target_cents"}
    assert (await alice.delete(f"/api/goals/{uuid.uuid4()}")).status_code == 404


async def test_goal_saving_lowers_what_the_budget_leaves(alice: AsyncClient) -> None:
    await alice.post("/api/imports", json=request())
    await alice.patch("/api/profile", json={"pay_cents": 200_000, "pay_frequency": "monthly"})
    before = (await alice.get("/api/budget")).json()["budget"]["left_over_cents"]
    await alice.post("/api/goals", json=TRIP)
    assert (await alice.get("/api/budget")).json()["budget"]["left_over_cents"] == before - 10_000
