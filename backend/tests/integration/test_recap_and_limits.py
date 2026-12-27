"""How a month went, limits people choose, and clearing a card."""

from httpx import AsyncClient

from tests.integration.test_bulk import load, looks, rows, undo
from tests.integration.test_categories import make
from tests.integration.test_imports import request


async def test_a_limit_gives_a_heads_up_for_the_newest_month_only(
    alice: AsyncClient, bob: AsyncClient
) -> None:
    for client in (alice, bob):
        await load(client, [("TIM HORTONS", "-9.00")] * 40)
    before = (await alice.get("/api/insights/overview")).json()["insights"]
    spent = before["comparison"]["current_cents"]
    await alice.put("/api/budget/targets/dining", json={"target_cents": spent})

    async def kinds(client: AsyncClient, month: str) -> list[str]:
        found = await client.get("/api/insights/overview", params={"month": month})
        return [tip["kind"] for tip in found.json()["insights"]["tips"]]

    newest, older = before["months"][:2]
    assert "near_limit" in await kinds(alice, newest)
    await alice.put("/api/budget/targets/dining", json={"target_cents": spent - 1})
    assert "over_limit" in await kinds(alice, newest)
    assert "over_limit" not in await kinds(alice, older)
    assert "over_limit" not in await kinds(bob, newest)


async def test_a_recap_is_for_finished_months(alice: AsyncClient, bob: AsyncClient) -> None:
    assert (await alice.get("/api/insights/recap")).json() == {"recap": None}
    await load(alice, [("TIM HORTONS", "-9.00")] * 40, start=0)
    recap = (await alice.get("/api/insights/recap")).json()["recap"]
    assert recap["month"] == "2026-01"
    assert recap["out_cents"] == 28 * 900
    assert [line["kind"] for line in recap["lines"]] == ["regular", "quiet_days"]
    assert (await alice.get("/api/insights/recap?month=2026-02")).json() == {"recap": None}
    assert (await alice.get("/api/insights/recap?month=soon")).status_code == 422
    assert (await bob.get("/api/insights/recap")).json() == {"recap": None}


async def card(client: AsyncClient, kind: str, cents: int) -> str:
    body = {"name": kind, "kind": kind, "balance_cents": cents}
    assert (await client.post("/api/accounts", json=body)).status_code == 204
    accounts = (await client.get("/api/accounts")).json()["accounts"]
    return next(account["id"] for account in accounts if account["name"] == kind)


async def test_what_it_takes_to_clear_a_card(alice: AsyncClient, bob: AsyncClient) -> None:
    visa = await card(alice, "credit_card", 100_000)
    path = f"/api/accounts/{visa}/payoff"
    start = (await alice.get(path)).json()
    assert (start["monthly_cents"], start["rate_bps"]) == (3_000, 2_099)
    assert start["faster"]["months"] < start["plan"]["months"]

    asked = (await alice.get(path, params={"monthly_cents": 10_000, "rate_bps": 0})).json()
    assert asked["plan"] == {"months": 10, "interest_cents": 0}
    assert asked["faster"] == {"months": 7, "interest_cents": 0}
    stuck = (await alice.get(path, params={"monthly_cents": 500})).json()
    assert stuck["plan"] is None
    assert stuck["month_interest_cents"] == 1_749

    assert (await alice.get(path, params={"monthly_cents": 0})).status_code == 422
    assert (await bob.get(path)).status_code == 404
    for kind, cents in (("chequing", 5_000), ("loan", 5_000)):
        other = await card(alice, kind, cents)
        assert (await alice.get(f"/api/accounts/{other}/payoff")).status_code == 422


async def test_guesses_are_accepted_together_and_undone_together(
    alice: AsyncClient, bob: AsyncClient
) -> None:
    names = ["KABOB HUT", "KABOB HUT", "KESTREL", "OAKEN", "KABOB HUT"]
    await load(alice, [(name, "-5.00") for name in names])
    before = await looks(alice)
    assert {category for category, _ in before} == {"uncategorized"}
    ids = {row["description"]: row["id"] for row in await rows(alice)}
    own = await make(alice, "Books")
    answers = [
        {"transaction_id": ids["KABOB HUT"], "category": "dining"},
        {"transaction_id": ids["KESTREL"], "category": own},
    ]
    assert (
        await bob.post("/api/transactions/bulk/shops", json={"answers": answers[:1]})
    ).status_code == 404

    changed = await alice.post("/api/transactions/bulk/shops", json={"answers": answers})
    assert changed.json()["updated"] == 4
    after = [category for category, _ in await looks(alice)]
    assert after == ["dining", "dining", own, "uncategorized", "dining"]

    # They are remembered for the next statement too.
    await alice.post(
        "/api/imports",
        json=request("Date,Description,Amount\n2026-06-01,KABOB HUT,-7.00\n"),
    )
    assert (await looks(alice))[-1] == ("dining", "user")

    assert (await undo(alice, changed.json()["change_id"])).status_code == 200
    assert {category for category, _ in await looks(alice)} == {"uncategorized"}


async def test_answers_for_shops_are_all_or_nothing(alice: AsyncClient) -> None:
    await load(alice, [("KABOB HUT", "-5.00"), ("KESTREL", "-5.00")])
    first, second = [row["id"] for row in await rows(alice)]
    refused = await alice.post(
        "/api/transactions/bulk/shops",
        json={
            "answers": [
                {"transaction_id": first, "category": "dining"},
                {"transaction_id": second, "category": "own_0123456789abcdef"},
            ]
        },
    )
    assert refused.status_code >= 400
    assert {category for category, _ in await looks(alice)} == {"uncategorized"}
