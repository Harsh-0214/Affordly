"""Rating purchases, subscriptions, net worth and refunds, through the API."""

from datetime import date, timedelta
from typing import Any

from httpx import AsyncClient, Response

from tests.integration.test_bulk import rows
from tests.integration.test_imports import request

TODAY = date.today()  # noqa: DTZ011


async def load(client: AsyncClient, *items: tuple[int, str, str]) -> None:
    """Days ago, the shop and the amount."""
    lines = [f"{TODAY - timedelta(days=ago)},{shop},{amount}" for ago, shop, amount in items]
    text = "\n".join(["Date,Description,Amount", *lines]) + "\n"
    done = await client.post("/api/imports", json=request(text))
    assert done.status_code == 200, done.text


async def rate(client: AsyncClient, verdict: str | None, **picked: object) -> Response:
    return await client.post("/api/transactions/verdict", json={"verdict": verdict, **picked})


async def picture(client: AsyncClient) -> dict[str, Any]:
    found: dict[str, Any] = (await client.get("/api/worth-it/picture")).json()
    return found


async def sides(client: AsyncClient) -> dict[str, list[str | None]]:
    found: dict[str, list[str | None]] = {}
    for row in await rows(client):
        found.setdefault(row["description"], []).append(row["side"])
    return found


SHOPS = [
    (1, "TIM HORTONS", "-4.00"),
    (2, "TIM HORTONS", "-5.00"),
    (3, "UBER EATS", "-30.00"),
    (4, "NO FRILLS", "-80.00"),
    (5, "PAYROLL", "900.00"),
]


async def test_one_purchase_then_the_whole_shop(alice: AsyncClient) -> None:
    await load(alice, *SHOPS)
    coffee = (await rows(alice, "tim"))[0]["id"]
    done = await rate(alice, "bad", ids=[coffee])
    assert done.json() == {"updated": 1, "merchant": "TIM HORTONS", "others": 1}
    assert await sides(alice) == {
        "TIM HORTONS": ["bad", "open"],
        "UBER EATS": ["open"],
        "NO FRILLS": ["need"],
        "PAYROLL": [None],
    }
    opinion = {"merchant": "TIM HORTONS", "opinion": "keep"}
    await alice.put("/api/worth-it/opinions", json=opinion)
    assert (await sides(alice))["TIM HORTONS"] == ["bad", "good"]
    assert (await rate(alice, None, ids=[coffee])).json()["updated"] == 1
    assert (await sides(alice))["TIM HORTONS"] == ["good", "good"]


async def test_the_filter_agrees_with_what_each_row_says(alice: AsyncClient) -> None:
    await load(alice, *SHOPS)
    await rate(alice, "good", ids=[(await rows(alice, "uber"))[0]["id"]])
    await alice.put("/api/worth-it/opinions", json={"merchant": "TIM HORTONS", "opinion": "cut"})
    everything = await rows(alice)
    for side in ("need", "good", "bad", "open"):
        listed = (await alice.get(f"/api/transactions?side={side}")).json()["items"]
        expected = {row["id"] for row in everything if row["side"] == side}
        assert {row["id"] for row in listed} == expected


async def test_many_at_once_but_only_what_was_bought(alice: AsyncClient, bob: AsyncClient) -> None:
    await load(alice, *SHOPS)
    stale = await rate(alice, "good", filter={}, expected=4)
    assert stale.status_code == 409
    done = await rate(alice, "good", filter={}, expected=5)
    assert (done.json()["updated"], done.json()["merchant"]) == (4, None)
    assert (await sides(alice))["PAYROLL"] == [None]
    theirs = [(await rows(alice))[0]["id"]]
    assert (await rate(bob, "bad", ids=theirs)).status_code == 404
    assert (await rate(alice, "bad")).status_code == 422


async def test_the_picture_adds_up_to_what_was_spent(alice: AsyncClient) -> None:
    assert (await picture(alice))["months"] == []
    await load(alice, *SHOPS)
    before = await picture(alice)
    assert [shop["merchant"] for shop in before["to_rate"]] == ["UBER EATS", "TIM HORTONS"]
    assert before["to_rate_count"] == 2
    await rate(alice, "bad", ids=[(await rows(alice, "uber"))[0]["id"]])
    after = await picture(alice)
    parts = ("need_cents", "good_cents", "bad_cents", "open_cents")
    assert sum(month[part] for month in after["months"] for part in parts) == 11_900
    assert sum(month["bad_cents"] for month in after["months"]) == 3_000
    [regret] = after["regrets"]
    assert (regret["merchant"], regret["is_cutting"]) == ("UBER EATS", False)
    assert [shop["merchant"] for shop in after["to_rate"]] == ["TIM HORTONS"]


async def test_a_good_buy_is_never_called_a_waste(alice: AsyncClient) -> None:
    await load(alice, *[(n, "UBER EATS", "-30.00") for n in range(1, 60, 6)])
    assert (await alice.get("/api/worth-it")).json()["review"]["waste"]
    await rate(alice, "good", filter={"search": "uber"}, expected=10)
    assert (await alice.get("/api/worth-it")).json()["review"]["waste"] == []


async def test_a_typed_purchase_keeps_its_answer_when_the_bank_catches_up(
    alice: AsyncClient,
) -> None:
    await load(alice, (9, "TIM HORTONS", "-4.00"))
    account = (await alice.get("/api/accounts")).json()["accounts"][0]["id"]
    typed = {
        "account_id": account,
        "posted_on": str(TODAY - timedelta(days=2)),
        "description": "Shoes",
        "amount_cents": -9_000,
    }
    shoes = (await alice.post("/api/transactions", json=typed)).json()["id"]
    await rate(alice, "bad", ids=[shoes])
    await alice.put(f"/api/refunds/{shoes}", json={"amount_cents": 9_000})
    await load(alice, (1, "SHOE STORE 12", "-90.00"))
    [row] = await rows(alice, "shoe")
    assert (row["is_manual"], row["verdict"]) == (False, "bad")
    assert row["refund"] == {"amount_cents": 9_000, "refunded_on": None}


async def test_a_refund_is_spotted_and_comes_off_the_purchase(alice: AsyncClient) -> None:
    await load(alice, (20, "WINNERS", "-60.00"), (1, "TIM HORTONS", "-4.00"))
    [top] = await rows(alice, "winners")
    await rate(alice, "bad", ids=[top["id"]])
    path = f"/api/refunds/{top['id']}"
    assert (await alice.put(path, json={"amount_cents": 6_001})).status_code == 422
    assert (await alice.put(path, json={"amount_cents": 6_000})).status_code == 204
    waiting = (await alice.get("/api/refunds")).json()
    assert (waiting["total_cents"], waiting["items"][0]["deposit"]) == (6_000, None)

    await load(alice, (2, "WINNERS", "60.00"))
    [found] = (await alice.get("/api/refunds")).json()["items"]
    assert found["deposit"]["posted_on"] == str(TODAY - timedelta(days=2))
    week = (await alice.get("/api/insights/week")).json()["week"]
    assert week["action"]["kind"] == "refund"

    back = {"deposit_id": found["deposit"]["id"]}
    assert (await alice.post(f"{path}/back", json=back)).status_code == 204
    assert (await alice.get("/api/refunds")).json() == {"items": [], "total_cents": 0}
    months = (await picture(alice))["months"]
    assert sum(month["bad_cents"] for month in months) == 0
    bought = next(row for row in await rows(alice, "winners") if row["amount_cents"] < 0)
    assert bought["refund"]["refunded_on"] == str(TODAY - timedelta(days=2))


async def test_refunds_are_private_and_only_for_purchases(
    alice: AsyncClient, bob: AsyncClient
) -> None:
    await load(alice, *SHOPS)
    pay = (await rows(alice, "payroll"))[0]["id"]
    coffee = (await rows(alice, "tim"))[0]["id"]
    body = {"amount_cents": 100}
    assert (await alice.put(f"/api/refunds/{pay}", json=body)).status_code == 422
    assert (await bob.put(f"/api/refunds/{coffee}", json=body)).status_code == 404
    assert (await alice.put(f"/api/refunds/{coffee}", json=body)).status_code == 204
    assert (await bob.post(f"/api/refunds/{coffee}/back", json={})).status_code == 404
    assert (await bob.delete(f"/api/refunds/{coffee}")).status_code == 404
    wrong = {"deposit_id": pay}
    assert (await alice.post(f"/api/refunds/{coffee}/back", json=wrong)).status_code == 422
    assert (await alice.delete(f"/api/refunds/{coffee}")).status_code == 204
    assert (await alice.delete(f"/api/refunds/{coffee}")).status_code == 404


async def test_the_demo_shows_all_of_it(client: AsyncClient) -> None:
    await client.post("/api/demo", json={})
    found = await picture(client)
    assert found["regrets"]
    assert found["patterns"]
    assert found["to_rate"]
    assert found["months"][-2]["good_cents"] + found["months"][-1]["good_cents"] > 0
    assert (await client.get("/api/refunds")).json()["items"]

    subscriptions = (await client.get("/api/subscriptions")).json()
    active = [item for item in subscriptions["items"] if item["is_active"]]
    assert subscriptions["yearly_cents"] == sum(item["yearly_cents"] for item in active)
    netflix = next(item for item in active if item["merchant"].startswith("NETFLIX"))
    assert (netflix["rise_yearly_cents"], netflix["is_need"]) == (2_400, False)

    worth = (await client.get("/api/accounts/net-worth")).json()["net_worth"]
    accounts = (await client.get("/api/accounts")).json()
    assert worth["points"][-1]["cents"] == accounts["net_cents"]
    assert len(worth["points"]) > 20


async def test_adding_by_hand_starts_from_what_they_usually_buy(alice: AsyncClient) -> None:
    empty = {"usuals": [], "categories": [], "account_id": None}
    assert (await alice.get("/api/quick-add")).json() == empty
    await load(
        alice,
        *[(n, "TIM HORTONS", "-4.00") for n in (1, 3, 4)],
        (2, "TIM HORTONS", "-9.00"),
        (5, "NO FRILLS", "-80.00"),
    )
    found = (await alice.get("/api/quick-add")).json()
    assert found["usuals"] == [
        {"merchant": "TIM HORTONS", "category": "dining", "amount_cents": 400}
    ]
    assert found["categories"] == ["dining", "groceries"]
    account = (await alice.get("/api/accounts")).json()["accounts"][0]["id"]
    assert found["account_id"] == account
