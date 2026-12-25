import uuid
from datetime import UTC, datetime, timedelta

import pytest
from httpx import AsyncClient

from affordly.domain.periods import add_months
from tests.integration.test_imports import request

CHEQUING = {
    "name": " Chequing ",
    "kind": "chequing",
    "balance_cents": 200_000,
    "is_spendable": True,
}
TFSA = {"name": "TFSA", "kind": "tfsa", "balance_cents": 1_500_000}
VISA = {"name": "Visa", "kind": "credit_card", "balance_cents": 50_000, "is_spendable": True}
TODAY = datetime.now(UTC).date()
PAY = {
    "pay_cents": 200_000,
    "pay_frequency": "biweekly",
    "next_pay_date": (TODAY + timedelta(days=5)).isoformat(),
    "cushion_cents": 0,
}


def yearly(days_away: int) -> dict[str, object]:
    first = (TODAY + timedelta(days=days_away)).isoformat()
    return {
        "name": "Life insurance",
        "amount_cents": 50_000,
        "frequency": "yearly",
        "first_date": first,
    }


async def ask(client: AsyncClient, price: int = 100) -> dict[str, dict[str, object]]:
    response = await client.post("/api/affordability", json={"item": "Mug", "price_cents": price})
    body: dict[str, dict[str, object]] = response.json()
    return body


async def test_account_lifecycle(alice: AsyncClient) -> None:
    for account in (CHEQUING, TFSA, VISA):
        assert (await alice.post("/api/accounts", json=account)).status_code == 204
    listing = (await alice.get("/api/accounts")).json()
    assert (listing["owned_cents"], listing["owed_cents"]) == (1_700_000, 50_000)
    assert listing["net_cents"] == 1_650_000
    assert (listing["spendable_cents"], listing["put_away_cents"]) == (200_000, 1_500_000)
    chequing, _, visa = listing["accounts"]
    assert (chequing["name"], chequing["is_spendable"]) == ("Chequing", True)
    assert (visa["is_owed"], visa["is_spendable"]) == (True, False)

    path = f"/api/accounts/{visa['id']}"
    assert (await alice.put(path, json={**VISA, "balance_cents": 0})).status_code == 204
    assert (await alice.get("/api/accounts")).json()["owed_cents"] == 0
    assert (await alice.delete(path)).status_code == 204
    assert len((await alice.get("/api/accounts")).json()["accounts"]) == 2


async def test_two_accounts_cannot_share_a_name(alice: AsyncClient) -> None:
    await alice.post("/api/accounts", json=CHEQUING)
    await alice.post("/api/accounts", json=TFSA)
    again = await alice.post("/api/accounts", json={**TFSA, "name": "chequing"})
    assert (again.status_code, again.json()["error"]["code"]) == (422, "name_taken")
    [chequing, _] = (await alice.get("/api/accounts")).json()["accounts"]
    rename = {**CHEQUING, "name": "tfsa"}
    assert (await alice.put(f"/api/accounts/{chequing['id']}", json=rename)).status_code == 422
    assert (await alice.put(f"/api/accounts/{chequing['id']}", json=CHEQUING)).status_code == 204


async def test_accounts_and_payments_are_private(alice: AsyncClient, bob: AsyncClient) -> None:
    await alice.post("/api/accounts", json=CHEQUING)
    await alice.post("/api/payments", json=yearly(90))
    before = (await alice.get("/api/accounts")).json(), (await alice.get("/api/payments")).json()
    account = f"/api/accounts/{before[0]['accounts'][0]['id']}"
    payment = f"/api/payments/{before[1]['payments'][0]['id']}"

    assert (await bob.get("/api/accounts")).json()["accounts"] == []
    assert (await bob.get("/api/payments")).json()["payments"] == []
    assert (await bob.put(account, json=TFSA)).status_code == 404
    assert (await bob.delete(account)).status_code == 404
    assert (await bob.put(payment, json=yearly(1))).status_code == 404
    assert (await bob.delete(payment)).status_code == 404
    after = (await alice.get("/api/accounts")).json(), (await alice.get("/api/payments")).json()
    assert after == before


async def test_payment_lifecycle(alice: AsyncClient) -> None:
    due = add_months(TODAY, 3)
    body = {**yearly(0), "first_date": due.isoformat()}
    assert (await alice.post("/api/payments", json=body)).status_code == 204
    listing = (await alice.get("/api/payments")).json()
    [payment] = listing["payments"]
    assert payment["next_date"] == due.isoformat()
    assert listing["monthly_total_cents"] == 4_167

    path = f"/api/payments/{payment['id']}"
    monthly = {**body, "frequency": "monthly", "amount_cents": 2_000}
    assert (await alice.put(path, json=monthly)).status_code == 204
    assert (await alice.get("/api/payments")).json()["monthly_total_cents"] == 2_000
    assert (await alice.delete(path)).status_code == 204
    assert (await alice.get("/api/payments")).json()["payments"] == []


@pytest.mark.parametrize("path", ["/api/accounts", "/api/payments"])
async def test_input_is_checked(alice: AsyncClient, path: str) -> None:
    bad = await alice.post(path, json={"name": "a\u0000b", "kind": "piggy", "amount_cents": -1})
    assert bad.status_code == 422
    assert "name" in bad.json()["error"]["fields"]
    assert (await alice.delete(f"{path}/{uuid.uuid4()}")).status_code == 404


async def test_answers_use_accounts_cards_and_coming_bills(alice: AsyncClient) -> None:
    await alice.post("/api/imports", json=request())
    await alice.patch("/api/profile", json={**PAY, "cash_cents": 999_999})
    typed = (await ask(alice))["working"]
    assert (typed["cash_cents"], typed["cash_is_from_accounts"]) == (999_999, False)

    await alice.post("/api/accounts", json={**CHEQUING, "name": "Joint"})
    await alice.post("/api/accounts", json=TFSA)
    before = (await ask(alice))["working"]
    assert (before["cash_cents"], before["cash_is_from_accounts"]) == (200_000, True)

    await alice.post("/api/accounts", json=VISA)
    await alice.post("/api/payments", json=yearly(20))
    after = (await ask(alice))["working"]
    assert (after["card_debt_cents"], after["set_aside_cents"]) == (50_000, 50_000)
    assert after["spare_now_cents"] == before["spare_now_cents"] - 100_000  # type: ignore[operator]
    assert after["monthly_free_cents"] == before["monthly_free_cents"] - 4_167  # type: ignore[operator]
    assert (await alice.get("/api/profile")).json()["accounts_cash_cents"] == 150_000


async def test_scheduled_payments_lower_what_the_budget_and_goals_leave(alice: AsyncClient) -> None:
    await alice.post("/api/imports", json=request())
    await alice.patch("/api/profile", json=PAY)
    budget = (await alice.get("/api/budget")).json()["budget"]
    goals = (await alice.get("/api/goals")).json()
    await alice.post("/api/payments", json=yearly(90))
    after = (await alice.get("/api/budget")).json()["budget"]
    assert after["scheduled_cents"] == 4_167
    assert after["left_over_cents"] == budget["left_over_cents"] - 4_167
    available = (await alice.get("/api/goals")).json()["monthly_available_cents"]
    assert available == goals["monthly_available_cents"] - 4_167


async def test_an_import_joins_the_account_already_there(alice: AsyncClient) -> None:
    name = request()["account_name"]
    await alice.post("/api/accounts", json={**CHEQUING, "name": name})
    await alice.post("/api/imports", json=request())
    [account] = (await alice.get("/api/accounts")).json()["accounts"]
    assert account["balance_cents"] == 200_000
    assert account["transaction_count"] > 0
