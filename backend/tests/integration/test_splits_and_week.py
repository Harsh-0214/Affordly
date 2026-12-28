"""One purchase in several parts, friends who owe you, and the weekly check-in."""

from typing import Any

from httpx import AsyncClient, Response

from tests.integration.test_bulk import bulk, load, looks, rows, undo
from tests.integration.test_categories import make

GROCERIES = {"amount_cents": 6_000, "category": "groceries"}
GIFT = {"amount_cents": 1_000, "category": "giving"}
SAM = {"amount_cents": 3_000, "owed_by": "Sam"}


async def split(client: AsyncClient, item: str, *parts: dict[str, object]) -> Response:
    return await client.put(f"/api/transactions/{item}/split", json={"parts": list(parts)})


async def spending(client: AsyncClient) -> dict[str, int]:
    grid = (await client.get("/api/insights/months")).json()
    return {row["category"]: sum(row["cents"]) for row in grid["rows"]}


async def owed(client: AsyncClient) -> dict[str, Any]:
    found: dict[str, Any] = (await client.get("/api/owed")).json()
    return found


async def test_every_total_counts_the_parts(alice: AsyncClient) -> None:
    await load(alice, [("COSTCO", "-100.00"), ("TIM HORTONS", "-4.00")])
    costco = (await rows(alice, "costco"))[0]["id"]
    done = await split(alice, costco, GROCERIES, GIFT, SAM)
    assert done.status_code == 200, done.text
    assert [(p["amount_cents"], p["category"], p["owed_by"]) for p in done.json()["parts"]] == [
        (-6_000, "groceries", None),
        (-1_000, "giving", None),
        (-3_000, "transfers", "Sam"),
    ]
    assert await spending(alice) == {"groceries": 6_000, "giving": 1_000, "dining": 400}

    gifts = (await alice.get("/api/transactions?category=giving")).json()
    assert (gifts["total"], gifts["out_cents"]) == (1, 1_000)
    everything = (await alice.get("/api/transactions")).json()
    assert (everything["total"], everything["out_cents"]) == (2, 10_400)
    account = (await alice.get("/api/accounts")).json()["accounts"][0]
    detail = (await alice.get(f"/api/accounts/{account['id']}")).json()
    assert detail["transaction_count"] == 2

    back = await alice.delete(f"/api/transactions/{costco}/split")
    assert back.json()["parts"] == []
    assert await spending(alice) == {back.json()["category"]: 10_000, "dining": 400}
    assert (await alice.delete(f"/api/transactions/{costco}/split")).status_code == 404


async def test_a_split_that_does_not_fit_is_refused(alice: AsyncClient, bob: AsyncClient) -> None:
    await load(alice, [("COSTCO", "-100.00")])
    costco = (await rows(alice))[0]["id"]
    assert (await split(alice, costco, GROCERIES, GIFT)).status_code == 422
    assert (await split(alice, costco, {**GROCERIES, "owed_by": "Sam"}, SAM)).status_code == 422
    assert (await split(alice, costco, {"amount_cents": 7_000}, SAM)).status_code == 422
    assert (await split(bob, costco, GROCERIES, GIFT, SAM)).status_code == 404
    theirs = await make(bob, "Bingo")
    mine = {"amount_cents": 7_000, "category": theirs}
    assert (await split(alice, costco, mine, SAM)).status_code == 404
    assert await rows(alice) == await rows(alice, "costco")
    assert (await rows(alice))[0]["parts"] == []


async def test_nothing_else_sorts_a_split_purchase(alice: AsyncClient) -> None:
    await load(alice, [("COSTCO", "-100.00")] * 3)
    ids = [row["id"] for row in await rows(alice)]
    await split(alice, ids[0], GROCERIES, GIFT, SAM)
    one = await alice.patch(f"/api/transactions/{ids[0]}/category", json={"category": "fees"})
    assert one.status_code == 409
    await alice.patch(f"/api/transactions/{ids[1]}/category", json={"category": "shopping"})
    assert await spending(alice) == {"shopping": 20_000, "groceries": 6_000, "giving": 1_000}

    many = (await bulk(alice, "travel", filter={"search": "costco"}, expected=3)).json()
    assert (many["updated"], many["still_split"]) == (2, 1)
    assert await spending(alice) == {"travel": 20_000, "groceries": 6_000, "giving": 1_000}
    await undo(alice, many["change_id"])
    assert await spending(alice) == {"shopping": 20_000, "groceries": 6_000, "giving": 1_000}


async def test_removing_a_category_leaves_the_other_parts(alice: AsyncClient) -> None:
    await load(alice, [("COSTCO", "-100.00")])
    costco = (await rows(alice))[0]["id"]
    snacks = await make(alice, "Snacks")
    await split(alice, costco, {"amount_cents": 7_000, "category": snacks}, SAM)
    await alice.delete(f"/api/categories/{snacks}")
    assert await spending(alice) == {"uncategorized": 7_000}
    assert (await owed(alice))["total_cents"] == 3_000
    waiting = (await alice.get("/api/transactions?category=uncategorized")).json()
    assert waiting["total"] == 1
    assert (await alice.get("/api/transactions/unsorted")).json()["shops"] == []


async def test_a_friend_pays_back(alice: AsyncClient, bob: AsyncClient) -> None:
    await load(alice, [("PIZZA PLACE", "-100.00"), ("E-TRANSFER SAM LEE", "30.00")])
    pizza = (await rows(alice, "pizza"))[0]["id"]
    dinner = {"amount_cents": 7_000, "category": "dining"}
    await split(alice, pizza, dinner, SAM)
    found = await owed(alice)
    assert found["total_cents"] == 3_000
    [debt] = found["items"]
    assert (debt["owed_by"], debt["description"]) == ("Sam", "PIZZA PLACE")
    assert debt["deposit"]["description"] == "E-TRANSFER SAM LEE"
    assert await owed(bob) == {"items": [], "total_cents": 0}
    path = f"/api/owed/{debt['id']}"
    paid = {"is_paid_back": True, "deposit_id": debt["deposit"]["id"]}
    assert (await bob.put(path, json=paid)).status_code == 404
    wrong = await alice.put(path, json={**paid, "deposit_id": pizza})
    assert wrong.status_code == 422

    assert (await alice.put(path, json=paid)).status_code == 204
    assert (await owed(alice))["items"] == []
    assert await looks(alice, "sam") == [("transfers", "hand")]
    assert await spending(alice) == {"dining": 7_000}

    # Moving another part around does not make Sam owe it all over again.
    await split(alice, pizza, {**dinner, "category": "giving"}, SAM)
    assert (await owed(alice))["items"] == []
    part = (await rows(alice, "pizza"))[0]["parts"][1]
    assert (await alice.put(f"/api/owed/{part['id']}", json={"is_paid_back": False})).is_success  # type: ignore[index]
    assert (await owed(alice))["total_cents"] == 3_000


async def typed(client: AsyncClient, **changes: object) -> dict[str, Any]:
    account = (await client.get("/api/accounts")).json()["accounts"][0]["id"]
    body = {
        "account_id": account,
        "posted_on": "2026-01-10",
        "description": "Market",
        "amount_cents": -10_000,
        "category": "groceries",
        **changes,
    }
    saved: dict[str, Any] = (await client.post("/api/transactions", json=body)).json()
    return {"id": saved["id"], "body": body}


async def test_the_statement_takes_over_the_parts_of_a_typed_entry(alice: AsyncClient) -> None:
    await load(alice, [("TIM HORTONS", "-4.00")])
    entry = await typed(alice)
    await split(alice, entry["id"], GROCERIES, GIFT, SAM)
    await load(alice, [("CITY MARKET 12", "-100.00")], start=10)
    [bank] = await rows(alice, "market")
    assert bank["description"] == "CITY MARKET 12"
    assert len(bank["parts"]) == 3
    assert await spending(alice) == {"groceries": 6_000, "giving": 1_000, "dining": 400}


async def test_changing_the_amount_of_a_typed_entry_drops_its_parts(alice: AsyncClient) -> None:
    await load(alice, [("TIM HORTONS", "-4.00")])
    entry = await typed(alice)
    await split(alice, entry["id"], GROCERIES, GIFT, SAM)
    path = f"/api/transactions/{entry['id']}"
    renamed = await alice.put(path, json={**entry["body"], "description": "Farm market"})
    assert len(renamed.json()["parts"]) == 3
    changed = await alice.put(path, json={**entry["body"], "amount_cents": -5_000})
    assert changed.json()["parts"] == []
    assert (await spending(alice))["groceries"] == 5_000
    assert (await alice.delete(path)).status_code == 204


async def test_the_week_and_what_could_be_trimmed(alice: AsyncClient, bob: AsyncClient) -> None:
    assert (await alice.get("/api/insights/week")).json() == {"week": None}
    await load(alice, [("TIM HORTONS", "-9.00")] * 56, start=0)
    week = (await alice.get("/api/insights/week")).json()["week"]
    assert week["spent_cents"] == week["usual_cents"] == 6_300
    assert week["days"] == [900] * 7
    assert week["categories"] == [{"category": "dining", "cents": 6_300, "usual_cents": 6_300}]
    # The statements are from long ago, so that comes first.
    assert week["action"]["kind"] == "import"
    assert (await bob.get("/api/insights/week")).json() == {"week": None}
    trims = (await alice.get("/api/goals")).json()["could_trim"]
    assert [trim["category"] for trim in trims] == ["dining"]
