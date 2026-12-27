"""How each account is doing, in the list and on its own page."""

import uuid
from datetime import date, timedelta

import pytest
from httpx import AsyncClient

from affordly.api import accounts as accounts_api
from tests.integration.test_accounts import CHEQUING, TFSA, TODAY, VISA
from tests.integration.test_imports import request

HOLDING = {"symbol": "XEQT", "quantity": "10", "value_cents": 40_000, "cost_cents": 30_000}


def statement(
    *rows: tuple[str, str, str],
    account: str = "Chequing",
    kind: str = "chequing",
    balance: tuple[int, str] | None = None,
) -> dict[str, object]:
    lines = ["Date,Description,Amount", *(",".join(row) for row in rows)]
    body = {**request("\n".join(lines) + "\n", account), "account_kind": kind}
    if balance:
        body["balance"] = {"cents": balance[0], "as_of": balance[1]}
    return body


MARCH = statement(
    ("2026-03-02", "METRO #12", "-50.00"),
    ("2026-03-10", "NORTHSHORE PAYROLL", "1000.00"),
    ("2026-03-20", "TIM HORTONS #1", "-5.00"),
    balance=(500_000, "2026-03-20"),
)


async def listed(client: AsyncClient) -> dict[str, dict[str, object]]:
    found = (await client.get("/api/accounts")).json()["accounts"]
    return {account["name"]: account for account in found}


async def page_of(client: AsyncClient, name: str) -> dict[str, object]:
    reply = await client.get(f"/api/accounts/{(await listed(client))[name]['id']}")
    assert reply.status_code == 200, reply.text
    body: dict[str, object] = reply.json()
    return body


async def test_a_page_tells_everything_about_one_account(alice: AsyncClient) -> None:
    await alice.post("/api/imports", json=MARCH)
    await alice.post(
        "/api/imports",
        json=statement(("2026-03-04", "NETFLIX", "-20.00"), account="Visa", kind="credit_card"),
    )
    page = await page_of(alice, "Chequing")
    [line] = page["history"]["lines"]  # type: ignore[index]
    assert (line[0], line[-1]) == (
        {"day": "2026-03-02", "cents": 400_500},
        {"day": "2026-03-20", "cents": 500_000},
    )
    assert page["months"] == [{"month": "2026-03", "in_cents": 100_000, "out_cents": 5_500}]
    assert page["categories"] == [
        {"category": "groceries", "cents": 5_000},
        {"category": "dining", "cents": 500},
    ]
    assert (page["transaction_count"], page["first_day"], page["last_day"]) == (
        3,
        "2026-03-02",
        "2026-03-20",
    )
    assert page["holdings"] == []
    progress = (await listed(alice))["Chequing"]["progress"]
    assert progress == page["progress"]
    assert (progress["is_line"], progress["change_cents"]) == (True, 99_500)  # type: ignore[index]


async def test_a_card_shows_what_is_owed(alice: AsyncClient) -> None:
    await alice.post(
        "/api/imports",
        json=statement(
            ("2026-03-04", "NETFLIX", "-20.00"),
            ("2026-03-09", "PAYMENT - THANK YOU", "300.00"),
            account="Visa",
            kind="credit_card",
            balance=(10_000, "2026-03-10"),
        ),
    )
    page = await page_of(alice, "Visa")
    [line] = page["history"]["lines"]  # type: ignore[index]
    assert (line[0]["cents"], line[-1]["cents"]) == (40_000, 10_000)
    assert page["progress"]["change_cents"] == -30_000  # type: ignore[index]


async def test_an_older_statement_adds_a_point_and_leaves_the_balance_alone(
    alice: AsyncClient,
) -> None:
    await alice.post("/api/imports", json=MARCH)
    older = statement(("2026-02-20", "METRO #12", "-10.00"), balance=(450_000, "2026-02-28"))
    summary = (await alice.post("/api/imports", json=older)).json()
    assert summary["balance_updated"] is False
    page = await page_of(alice, "Chequing")
    assert (page["balance_cents"], page["balance_updated_on"]) == (500_000, "2026-03-20")
    history = page["history"]
    assert history["known"] == [  # type: ignore[index]
        {"day": "2026-02-28", "cents": 450_000},
        {"day": "2026-03-20", "cents": 500_000},
    ]
    assert history["lines"][0][0] == {"day": "2026-02-20", "cents": 450_000}  # type: ignore[index]


async def test_a_tfsa_updated_twice_shows_two_points_and_its_gain(
    alice: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    earlier = TODAY - timedelta(days=40)
    with monkeypatch.context() as patch:
        patch.setattr(accounts_api, "today_for", lambda _: earlier)
        await alice.post("/api/accounts", json={**TFSA, "balance_cents": 35_000})
    assert (await listed(alice))["TFSA"]["progress"] is None
    await alice.put(
        "/api/investments",
        json={"account_name": "TFSA", "account_kind": "tfsa", "holdings": [HOLDING]},
    )
    page = await page_of(alice, "TFSA")
    points = [
        {"day": earlier.isoformat(), "cents": 35_000},
        {"day": TODAY.isoformat(), "cents": 40_000},
    ]
    assert page["history"] == {"known": points, "lines": [], "reason": "no_history"}
    assert page["progress"] == {"points": points, "is_line": False, "change_cents": 5_000}
    [held] = page["holdings"]  # type: ignore[misc]
    assert (held["symbol"], held["value_cents"], held["gain_cents"]) == ("XEQT", 40_000, 10_000)


async def test_an_account_with_nothing_in_it_says_so(alice: AsyncClient) -> None:
    await alice.post("/api/imports", json=request())
    page = await page_of(alice, "Chequing")
    assert page["history"] == {"known": [], "lines": [], "reason": "no_balance"}
    await alice.post("/api/accounts", json=VISA)
    empty = await page_of(alice, "Visa")
    assert (empty["months"], empty["first_day"], empty["progress"]) == ([], None, None)


async def test_a_page_is_private(alice: AsyncClient, bob: AsyncClient) -> None:
    await alice.post("/api/accounts", json=CHEQUING)
    account = (await listed(alice))["Chequing"]["id"]
    assert (await bob.get(f"/api/accounts/{account}")).status_code == 404
    assert (await bob.get(f"/api/accounts/{uuid.uuid4()}")).status_code == 404


async def test_a_new_name_does_not_make_an_old_balance_look_new(alice: AsyncClient) -> None:
    await alice.post("/api/imports", json=MARCH)
    account = (await listed(alice))["Chequing"]
    same = {"name": "Joint", "kind": "chequing", "balance_cents": 500_000, "is_spendable": True}
    path = f"/api/accounts/{account['id']}"
    assert (await alice.put(path, json=same)).status_code == 204
    page = await page_of(alice, "Joint")
    assert page["balance_updated_on"] == "2026-03-20"
    assert len(page["history"]["known"]) == 1  # type: ignore[index]
    # Saving it with nothing changed says that it is still right today.
    await alice.put(path, json=same)
    assert (await page_of(alice, "Joint"))["balance_updated_on"] == TODAY.isoformat()


async def test_turning_an_account_into_a_card_starts_its_history_again(alice: AsyncClient) -> None:
    await alice.post("/api/imports", json=MARCH)
    account = (await listed(alice))["Chequing"]
    card = {"name": "Chequing", "kind": "credit_card", "balance_cents": 500_000}
    await alice.put(f"/api/accounts/{account['id']}", json=card)
    page = await page_of(alice, "Chequing")
    assert page["history"]["known"] == [  # type: ignore[index]
        {"day": TODAY.isoformat(), "cents": 500_000}
    ]


async def test_the_demo_shows_how_every_account_is_doing(client: AsyncClient) -> None:
    await client.post("/api/demo", json={})
    accounts = await listed(client)
    assert {name: account["progress"]["is_line"] for name, account in accounts.items()} == {  # type: ignore[index]
        "Everyday chequing": True,
        "Savings": True,
        "TFSA": False,
        "Visa card": True,
    }
    savings = await page_of(client, "Savings")
    [line] = savings["history"]["lines"]  # type: ignore[index]
    assert line[-1]["cents"] == savings["balance_cents"]
    assert line[0]["cents"] >= 0
    assert date.fromisoformat(line[-1]["day"]) <= TODAY


async def test_a_wrong_balance_can_be_removed_but_only_by_its_owner(
    alice: AsyncClient, bob: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    wrong, right = TODAY - timedelta(days=2), TODAY
    typed = {**CHEQUING, "name": "Chequing"}
    with monkeypatch.context() as patch:
        patch.setattr(accounts_api, "today_for", lambda _: wrong)
        await alice.post("/api/accounts", json={**typed, "balance_cents": 4_500_000})
    path = f"/api/accounts/{(await listed(alice))['Chequing']['id']}"
    await alice.put(path, json={**typed, "balance_cents": 45_000})

    assert (await bob.delete(f"{path}/balances/{wrong}")).status_code == 404
    current = await alice.delete(f"{path}/balances/{right}")
    assert (current.status_code, current.json()["error"]["code"]) == (422, "current_balance")
    known = (await page_of(alice, "Chequing"))["history"]["known"]  # type: ignore[index]
    assert len(known) == 2

    assert (await alice.delete(f"{path}/balances/{wrong}")).status_code == 204
    page = await page_of(alice, "Chequing")
    assert page["history"]["known"] == [  # type: ignore[index]
        {"day": right.isoformat(), "cents": 45_000}
    ]
    assert page["balance_cents"] == 45_000
    assert (await alice.delete(f"{path}/balances/{wrong}")).status_code == 404


async def test_rows_dated_after_today_do_not_move_the_balance(alice: AsyncClient) -> None:
    def ago(days: int) -> str:
        return (TODAY - timedelta(days=days)).isoformat()

    rows = [(ago(4), "METRO", "-10.00"), (ago(2), "METRO", "-20.00"), (ago(-1), "RENT", "-900.00")]
    await alice.post("/api/imports", json=statement(*rows, balance=(50_000, ago(2))))
    page = await page_of(alice, "Chequing")
    [line] = page["history"]["lines"]  # type: ignore[index]
    assert line[-1] == {"day": ago(2), "cents": 50_000}
    assert (page["last_day"], page["transaction_count"]) == (ago(2), 3)
    assert page["progress"]["change_cents"] == -2_000  # type: ignore[index]
    assert (await listed(alice))["Chequing"]["progress"] == page["progress"]
