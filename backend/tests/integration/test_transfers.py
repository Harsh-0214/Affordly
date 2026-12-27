"""Paying a card or moving money between own accounts is never spending, fees or income."""

import itertools
from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from affordly.domain.categories import MONEY_IN
from affordly.models import MerchantRule, Transaction, User
from affordly.services.assistant import unsorted_merchants
from tests.integration.conftest import SignUp
from tests.integration.test_imports import request

CHEQUING = """Date,Description,Amount
2026-03-02,KESTREL & CO,-20.00
2026-03-05,CIBC VISA 1234 PAY,-500.00
2026-03-06,WWW 8837 OUT,-300.00
2026-03-19,CIBC VISA 1234 PAY,-650.00
2026-03-20,NORTHSHORE PAYROLL,2000.00
"""
CARD = """Date,Description,Amount
2026-03-04,NO FRILLS #3921,-80.00
2026-03-06,PAIEMENT - MERCI,500.00
2026-03-20,PAIEMENT - MERCI,650.00
2026-03-20,RETAIL INTEREST,-6.50
"""
SAVINGS = """Date,Description,Amount
2026-03-07,TFR-FR 6112,300.00
2026-03-31,INTEREST PAID,1.25
"""
FILES = {
    "Chequing": ("chequing", CHEQUING),
    "Visa": ("credit_card", CARD),
    "Savings": ("savings", SAVINGS),
}


async def add(client: AsyncClient, name: str) -> dict[str, Any]:
    kind, content = FILES[name]
    done = await client.post(
        "/api/imports", json={**request(content, account=name), "account_kind": kind}
    )
    assert done.status_code == 200, done.text
    result: dict[str, Any] = done.json()
    return result


async def rows(client: AsyncClient, **wanted: str) -> list[dict[str, Any]]:
    found = await client.get("/api/transactions", params={"limit": "100", **wanted})
    items: list[dict[str, Any]] = found.json()["items"]
    return items


async def sorted_as(client: AsyncClient) -> list[tuple[str, str, str, str]]:
    return sorted(
        (r["posted_on"], r["description"], r["category"], r["category_source"])
        for r in await rows(client)
    )


async def stored_as(
    db: AsyncSession, merchant: str, category: str, source: str, *, rule: bool = True
) -> None:
    """What an older version of the app left behind."""
    await db.execute(
        update(Transaction)
        .where(Transaction.merchant_key == merchant)
        .values(category=category, category_source=source)
    )
    if rule:
        [owner] = (
            await db.scalars(
                select(Transaction.user_id).where(Transaction.merchant_key == merchant).distinct()
            )
        ).all()
        db.add(
            MerchantRule(
                user_id=owner,
                merchant_key=merchant,
                is_money_in=category in MONEY_IN,
                category=category,
                source=source,
            )
        )
    await db.execute(update(User).values(sorted_version=0))
    await db.commit()


async def overview(client: AsyncClient) -> dict[str, int]:
    grid = (await client.get("/api/insights/months")).json()
    fees = [sum(row["cents"]) for row in grid["rows"] if row["category"] == "fees"]
    return {"out": sum(grid["out_cents"]), "in": sum(grid["in_cents"]), "fees": sum(fees)}


async def test_every_import_order_ends_the_same(sign_up: SignUp) -> None:
    results = []
    for number, order in enumerate(itertools.permutations(FILES)):
        client = await sign_up(f"order{number}@example.com")
        for name in order:
            await add(client, name)
        results.append(await sorted_as(client))
    assert all(result == results[0] for result in results)
    assert ("2026-03-05", "CIBC VISA 1234 PAY", "transfers", "move") in results[0]
    assert ("2026-03-06", "WWW 8837 OUT", "transfers", "move") in results[0]
    assert ("2026-03-20", "RETAIL INTEREST", "fees", "rule") in results[0]
    assert ("2026-03-02", "KESTREL & CO", "uncategorized", "none") in results[0]


async def test_a_row_the_ai_called_fees_repairs_itself(
    alice: AsyncClient, db: AsyncSession
) -> None:
    await add(alice, "Chequing")
    await stored_as(db, "CIBC VISA PAY", "fees", "ai")
    before = await overview(alice)
    assert before["fees"] == 115_000

    assert (await alice.get("/api/me")).status_code == 200
    after = await overview(alice)
    assert {r["category"] for r in await rows(alice, search="cibc")} == {"transfers"}
    assert before["out"] - after["out"] == 115_000
    assert after["fees"] == 0
    assert after["in"] == before["in"]


async def test_removing_the_other_half_decides_a_row_again(alice: AsyncClient) -> None:
    await add(alice, "Chequing")
    savings = await add(alice, "Savings")
    assert savings["unsorted"] == 0
    [moved] = await rows(alice, search="8837")
    assert (moved["category"], moved["category_source"]) == ("transfers", "move")

    [half] = await rows(alice, search="6112")
    assert (await alice.delete(f"/api/transactions/{half['id']}")).status_code == 204
    [alone] = await rows(alice, search="8837")
    assert alone["category"] == "uncategorized"


async def test_removing_the_other_account_decides_a_row_again(alice: AsyncClient) -> None:
    await add(alice, "Savings")
    await add(alice, "Chequing")
    accounts = (await alice.get("/api/accounts")).json()["accounts"]
    [savings] = [a["id"] for a in accounts if a["name"] == "Savings"]
    assert (await alice.delete(f"/api/accounts/{savings}")).status_code == 204
    [alone] = await rows(alice, search="8837")
    assert alone["category"] == "uncategorized"


async def test_rows_set_by_hand_never_change(alice: AsyncClient) -> None:
    await add(alice, "Chequing")
    [row] = await rows(alice, search="8837")
    await alice.patch(f"/api/transactions/{row['id']}/category", json={"category": "giving"})
    await add(alice, "Savings")
    [kept] = await rows(alice, search="8837")
    [other] = await rows(alice, search="6112")
    assert (kept["category"], kept["category_source"]) == ("giving", "hand")
    assert (other["category"], other["category_source"]) == ("transfers", "move")
    assert (await alice.get("/api/transfers/review")).json()["count"] == 0


async def test_their_own_fees_answer_waits_for_a_yes(alice: AsyncClient, db: AsyncSession) -> None:
    await add(alice, "Chequing")
    await add(alice, "Visa")
    await stored_as(db, "CIBC VISA PAY", "fees", "user")
    await alice.get("/api/me")
    before = await overview(alice)
    assert {r["category"] for r in await rows(alice, search="cibc")} == {"fees"}

    asked = (await alice.get("/api/transfers/review")).json()
    assert (asked["count"], asked["total_cents"]) == (2, 115_000)
    assert [item["posted_on"] for item in asked["items"]] == ["2026-03-19", "2026-03-05"]
    assert asked["items"][0]["category"] == "fees"

    done = await alice.post("/api/transfers/review", json={"accept": True})
    assert done.json() == {"updated": 2}
    after = await overview(alice)
    assert before["fees"] - after["fees"] == before["out"] - after["out"] == 115_000
    assert after["fees"] == 650
    assert (await alice.get("/api/transfers/review")).json()["count"] == 0
    assert await db.scalar(select(func.count()).select_from(MerchantRule)) == 0

    later = "Date,Description,Amount\n2026-04-19,CIBC VISA 1234 PAY,-90.00\n"
    await alice.post("/api/imports", json=request(later))
    [new] = await rows(alice, month="2026-04")
    assert new["category"] == "transfers"


async def test_no_is_remembered_even_for_later_rows(alice: AsyncClient, db: AsyncSession) -> None:
    await add(alice, "Chequing")
    await stored_as(db, "CIBC VISA PAY", "fees", "user")
    done = await alice.post("/api/transfers/review", json={"accept": False})
    assert done.json() == {"updated": 2}
    kept = await rows(alice, search="cibc")
    assert {(r["category"], r["category_source"]) for r in kept} == {("fees", "hand")}

    await add(alice, "Visa")
    later = "Date,Description,Amount\n2026-04-19,CIBC VISA 1234 PAY,-90.00\n"
    await alice.post("/api/imports", json=request(later))
    assert {r["category"] for r in await rows(alice, search="cibc")} == {"fees"}
    assert (await alice.get("/api/transfers/review")).json()["count"] == 0


async def test_an_answer_for_a_shop_stays_when_it_is_still_used(
    alice: AsyncClient, db: AsyncSession
) -> None:
    """One row there matches a transfer, and the other one matches nothing."""
    shop = (
        "Date,Description,Amount\n2026-03-06,WEALTHSIMPLE,-300.00\n2026-03-20,WEALTHSIMPLE,-12.00\n"
    )
    await alice.post("/api/imports", json=request(shop))
    await stored_as(db, "WEALTHSIMPLE", "giving", "user")
    await add(alice, "Savings")
    assert (await alice.get("/api/transfers/review")).json()["count"] == 1
    await alice.post("/api/transfers/review", json={"accept": True})
    found = {r["amount_cents"]: r["category"] for r in await rows(alice, search="wealthsimple")}
    assert found == {-30_000: "transfers", -1_200: "giving"}
    assert await db.scalar(select(MerchantRule.category)) == "giving"


async def test_both_halves_of_one_payment_count_once(alice: AsyncClient, db: AsyncSession) -> None:
    await add(alice, "Chequing")
    await add(alice, "Visa")
    await stored_as(db, "CIBC VISA PAY", "fees", "user")
    await stored_as(db, "PAIEMENT - MERCI", "shopping", "user")
    asked = (await alice.get("/api/transfers/review")).json()
    assert (asked["count"], asked["total_cents"]) == (4, 115_000)


async def test_the_review_is_private(
    alice: AsyncClient, bob: AsyncClient, db: AsyncSession
) -> None:
    await add(alice, "Chequing")
    await stored_as(db, "CIBC VISA PAY", "fees", "user")
    assert (await bob.get("/api/transfers/review")).json() == {
        "count": 0,
        "total_cents": 0,
        "items": [],
    }
    assert (await bob.post("/api/transfers/review", json={"accept": True})).json() == {"updated": 0}
    assert (await alice.get("/api/transfers/review")).json()["count"] == 2


@pytest.mark.parametrize("method", ["get", "post"])
async def test_the_review_needs_a_sign_in(client: AsyncClient, method: str) -> None:
    body = {"json": {"accept": True}} if method == "post" else {}
    assert (await client.request(method, "/api/transfers/review", **body)).status_code == 401


async def test_the_ai_never_sees_card_payments_or_transfers(
    alice: AsyncClient, db: AsyncSession
) -> None:
    await add(alice, "Chequing")
    await stored_as(db, "CIBC VISA PAY", "uncategorized", "none", rule=False)
    owner = (await db.scalars(select(User.id))).one()
    assert await unsorted_merchants(db, owner) == ["KESTREL & CO", "WWW OUT"]
