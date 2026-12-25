from httpx import AsyncClient

PLAN = {
    "price_cents": 50_000_000,
    "province": "AB",
    "saved_cents": 2_000_000,
    "monthly_cents": 100_000,
    "gross_income_cents": 9_000_000,
    "rate_bps": 450,
    "first_home_or_new": True,
}


async def test_house_plan_lifecycle(alice: AsyncClient, bob: AsyncClient) -> None:
    empty = {"plan": None, "result": None}
    assert (await alice.get("/api/house")).json() == empty
    saved = (await alice.put("/api/house", json=PLAN)).json()
    assert saved["plan"]["amortization_years"] == 25
    assert saved["result"]["cash_gap_cents"] == 2_500_000
    assert (await alice.get("/api/house")).json() == saved
    assert (await bob.get("/api/house")).json() == empty

    await bob.delete("/api/house")
    assert (await alice.get("/api/house")).json() == saved
    assert (await alice.delete("/api/house")).status_code == 204
    assert (await alice.get("/api/house")).json() == empty


async def test_house_saving_counts_as_a_goal(alice: AsyncClient) -> None:
    await alice.put("/api/house", json=PLAN)
    goals = (await alice.get("/api/goals")).json()
    assert goals["goals"] == []
    assert goals["monthly_total_cents"] == goals["house_monthly_cents"] == 100_000


async def test_house_input_is_checked(alice: AsyncClient) -> None:
    bad = {**PLAN, "price_cents": 0, "province": "XX", "rate_bps": 9_999, "amortization_years": 40}
    fields = (await alice.put("/api/house", json=bad)).json()["error"]["fields"]
    assert set(fields) == {"price_cents", "province", "rate_bps", "amortization_years"}


async def test_extreme_plans_still_get_an_answer(alice: AsyncClient) -> None:
    for change in (
        {"gross_income_cents": 0, "saved_cents": 0, "monthly_cents": 0},
        {"price_cents": 1_000_000_000, "rate_bps": 2_500, "amortization_years": 30},
        {"rate_bps": 0, "saved_cents": 10_000_000_000, "gross_income_cents": 10_000_000_000},
        {"down_payment_cents": 10_000_000_000, "debt_cents": 10_000_000_000},
    ):
        assert (await alice.put("/api/house", json={**PLAN, **change})).status_code == 200


async def test_rules_are_listed_with_sources(alice: AsyncClient) -> None:
    rules = (await alice.get("/api/house/rules")).json()
    assert {rule["status"] for rule in rules["rules"]} == {"verified", "unverified"}
    assert all(rule["sources"] for rule in rules["rules"])
