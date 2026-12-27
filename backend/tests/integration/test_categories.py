import csv
import io

from httpx import AsyncClient

from tests.integration.test_imports import request


async def make(client: AsyncClient, name: str = "Coffee", is_need: bool = False) -> str:
    created = await client.post("/api/categories", json={"name": name, "is_need": is_need})
    assert created.status_code == 200, created.text
    return str(created.json()["key"])


async def coffee(client: AsyncClient) -> dict[str, str]:
    found = await client.get("/api/transactions", params={"search": "tim"})
    item: dict[str, str] = found.json()["items"][0]
    return item


async def test_an_own_category_works_everywhere(alice: AsyncClient) -> None:
    await alice.post("/api/imports", json=request())
    key = await make(alice)
    path = f"/api/transactions/{(await coffee(alice))['id']}/category"
    changed = (await alice.patch(path, json={"category": key})).json()
    assert changed == {"updated": 3, "scope": "shop", "others": 0, "had_rule": False}

    # Remembered for the next import.
    more = "Date,Description,Amount\n2026-03-20,TIM HORTONS,-3.00\n"
    await alice.post("/api/imports", json=request(more))
    listed = (await alice.get("/api/transactions", params={"category": key})).json()
    assert listed["total"] == 4

    insights = (await alice.get("/api/insights/overview")).json()["insights"]
    assert key in {row["category"] for row in insights["comparison"]["categories"]}
    assert (
        await alice.put(f"/api/budget/targets/{key}", json={"target_cents": 900})
    ).status_code == 204
    lines = (await alice.get("/api/budget")).json()["budget"]["lines"]
    assert [line["target_cents"] for line in lines if line["category"] == key] == [900]

    exported = (await alice.get("/api/me/export/transactions")).text
    assert "Coffee" in {row[4] for row in csv.reader(io.StringIO(exported))}


async def test_removing_a_category_sorts_its_purchases_again(alice: AsyncClient) -> None:
    await alice.post("/api/imports", json=request())
    key = await make(alice)
    path = f"/api/transactions/{(await coffee(alice))['id']}/category"
    await alice.patch(path, json={"category": key})
    await alice.put(f"/api/budget/targets/{key}", json={"target_cents": 900})

    assert (await alice.delete(f"/api/categories/{key}")).status_code == 204
    assert (await alice.get("/api/categories")).json() == {"own": []}
    assert (await coffee(alice))["category"] == "dining"
    exported = (await alice.get("/api/me/export")).json()
    assert (exported["merchant_choices"], exported["budget_targets"]) == ([], [])


async def test_names_are_unique_and_can_change(alice: AsyncClient, bob: AsyncClient) -> None:
    key = await make(alice)
    again = await alice.post("/api/categories", json={"name": " coffee ", "is_need": False})
    assert again.json()["error"]["code"] == "name_taken"
    await make(bob)

    changed = await alice.put(f"/api/categories/{key}", json={"name": "COFFEE", "is_need": True})
    assert changed.json() == {"key": key, "name": "COFFEE", "is_need": True}


async def test_there_is_a_limit(alice: AsyncClient) -> None:
    for number in range(40):
        await make(alice, f"Category {number}")
    refused = await alice.post("/api/categories", json={"name": "More", "is_need": False})
    assert refused.json()["error"]["code"] == "too_many_categories"


async def test_nobody_can_use_or_change_another_persons_category(
    alice: AsyncClient, bob: AsyncClient
) -> None:
    key = await make(alice)
    await bob.post("/api/imports", json=request())
    body = {"name": "Mine", "is_need": True}
    transaction = f"/api/transactions/{(await coffee(bob))['id']}/category"
    for refused in (
        await bob.patch(transaction, json={"category": key}),
        await bob.put(f"/api/budget/targets/{key}", json={"target_cents": 1}),
        await bob.put(f"/api/categories/{key}", json=body),
        await bob.delete(f"/api/categories/{key}"),
    ):
        assert refused.status_code == 404
    assert (await bob.get("/api/categories")).json() == {"own": []}
    assert (await alice.get("/api/categories")).json()["own"][0]["name"] == "Coffee"


async def test_a_category_must_be_a_known_one(alice: AsyncClient) -> None:
    await alice.post("/api/imports", json=request())
    path = f"/api/transactions/{(await coffee(alice))['id']}/category"
    assert (await alice.patch(path, json={"category": "nonsense"})).status_code == 422
