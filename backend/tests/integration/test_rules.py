"""Anything that says "paydirect" is gambling, apart from the few that are not."""

import uuid

from httpx import AsyncClient

from tests.integration.test_bulk import PAYDIRECT, load, looks, rows, undo
from tests.integration.test_categories import make


async def add(client: AsyncClient, text: str, category: str, **more: object) -> dict[str, object]:
    saved = await client.post("/api/rules", json={"text": text, "category": category, **more})
    assert saved.status_code == 201, saved.text
    body: dict[str, object] = saved.json()
    return body


async def set_one(client: AsyncClient, row: dict[str, str], category: str) -> dict[str, object]:
    path = f"/api/transactions/{row['id']}/category"
    body: dict[str, object] = (await client.patch(path, json={"category": category})).json()
    return body


async def test_a_rule_sorts_old_and_new_rows(alice: AsyncClient) -> None:
    await load(alice, PAYDIRECT)
    gambling = await make(alice, "Gambling")
    rule = await add(alice, "paydirect", gambling)
    assert rule["count"] == 4
    assert await looks(alice, "paydirect") == [(gambling, "text")] * 4
    await load(alice, [("ONLINE PAYDIRECT 991", "-7.00")], start=40)
    assert (await looks(alice, "paydirect"))[-1] == (gambling, "text")
    assert (await alice.get("/api/rules")).json() == {
        "rules": [
            {
                "id": rule["id"],
                "text": "paydirect",
                "except_text": None,
                "category": gambling,
                "count": 5,
            }
        ]
    }


async def test_an_exception_stays_put_and_nothing_follows_it(alice: AsyncClient) -> None:
    await load(alice, PAYDIRECT)
    gambling = await make(alice, "Gambling")
    rule = await add(alice, "paydirect", gambling)
    odd = (await rows(alice, "paydirect"))[1]
    # The rule still covers the rest, so there is no offer to move them.
    assert await set_one(alice, odd, "giving") == {
        "updated": 1,
        "scope": "one",
        "others": 0,
        "had_rule": True,
    }

    async def check(rest: tuple[str, str], count: int) -> None:
        expected = [rest] * count
        expected[1] = ("giving", "hand")
        assert await looks(alice, "paydirect") == expected

    await check((gambling, "text"), 4)
    await load(alice, [("PAYDIRECT*LUCKY", "-7.00")], start=40)
    await check((gambling, "text"), 5)
    path = f"/api/rules/{rule['id']}"
    edited = await alice.put(path, json={"text": "paydirect", "category": "entertainment"})
    assert edited.json()["count"] == 4
    await check(("entertainment", "text"), 5)
    assert (await alice.delete(path)).status_code == 204
    await check(("uncategorized", "none"), 5)


async def test_preview_shows_what_would_change_and_changes_nothing(alice: AsyncClient) -> None:
    await load(alice, [*PAYDIRECT, ("PAYDIRECT*BACK", "3.00"), ("PAYDIRECT*TIM HORTONS", "-2.00")])
    first, *_, coffee = await rows(alice, "paydirect")
    await alice.patch(
        f"/api/transactions/{first['id']}/category", json={"category": "giving", "scope": "one"}
    )
    before = await looks(alice)
    shown = (await alice.post("/api/rules/preview", json={"text": " PayDirect "})).json()
    assert (shown["count"], shown["by_hand"]) == (5, 1)
    assert (shown["out_cents"], shown["in_cents"]) == (5_700, 300)
    assert first["id"] not in {row["id"] for row in shown["rows"]}
    # The odd ones out are at the top.
    assert (shown["rows"][0]["id"], shown["rows"][0]["category"]) == (coffee["id"], "dining")
    assert await looks(alice) == before

    without = {"text": "paydirect", "except_text": "lucky"}
    assert (await alice.post("/api/rules/preview", json=without)).json()["count"] == 3
    saved = await add(alice, category="fees", **without)
    assert saved["count"] == 3
    assert (await looks(alice, "lucky"))[1:] == [("uncategorized", "none")] * 2


async def test_rows_left_alone_never_change_until_the_rule_is_undone(alice: AsyncClient) -> None:
    await load(alice, PAYDIRECT)
    before = await looks(alice)
    items = await rows(alice)
    # Coffee does not fit the rule, so there is no reason to pin it.
    leave = [items[0]["id"], items[4]["id"]]
    rule = await add(alice, "paydirect", "fees", leave_alone=leave)
    assert rule["count"] == 3
    after = [("uncategorized", "hand"), *[("fees", "text")] * 3, ("dining", "rule")]
    assert await looks(alice) == after
    await load(alice, [("PAYDIRECT*LUCKY", "-7.00")], start=40)
    assert (await looks(alice))[:5] == after

    # Still unsorted, so an answer for the shop settles it.
    shop = (await alice.get("/api/transactions/unsorted")).json()["shops"][0]
    assert shop["transaction_id"] == items[0]["id"]

    assert (await undo(alice, str(rule["id"]))).status_code == 200
    assert (await looks(alice))[:5] == before
    assert (await alice.get("/api/rules")).json() == {"rules": []}


async def test_the_shop_answer_settles_rows_left_alone_while_unsorted(alice: AsyncClient) -> None:
    await load(alice, PAYDIRECT)
    first, second, *_ = await rows(alice, "lucky")
    rule = await add(alice, "paydirect", "fees", leave_alone=[first["id"], second["id"]])
    await alice.patch(
        f"/api/transactions/{first['id']}/category", json={"category": "giving", "scope": "shop"}
    )
    assert (await looks(alice, "lucky"))[:2] == [("giving", "hand")] * 2

    # The same from Sort the rest, with several shops at once.
    await undo(alice, str(rule["id"]))
    third = (await rows(alice, "tickets"))[0]
    await add(alice, "tickets", "fees", leave_alone=[third["id"]])
    body = {"category": "travel", "ids": [third["id"]], "remember_shops": True}
    assert (await alice.post("/api/transactions/bulk", json=body)).json()["updated"] == 1
    assert await looks(alice, "tickets") == [("travel", "hand")]


async def test_the_longest_rule_wins_and_the_preview_knows(alice: AsyncClient) -> None:
    await load(alice, PAYDIRECT)
    longer = await add(alice, "paydirect*tickets", "entertainment")
    shown = (await alice.post("/api/rules/preview", json={"text": "paydirect"})).json()
    assert shown["count"] == 3
    await add(alice, "paydirect", "fees")
    assert (await looks(alice, "tickets"))[0] == ("entertainment", "text")
    counts = {r["text"]: r["count"] for r in (await alice.get("/api/rules")).json()["rules"]}
    assert counts == {"paydirect": 3, "paydirect*tickets": 1}
    # While changing a rule, its old words do not count.
    body = {"text": "paydirect*t", "rule_id": longer["id"]}
    assert (await alice.post("/api/rules/preview", json=body)).json()["count"] == 1


async def test_wildcards_in_a_rule_are_plain_text(alice: AsyncClient) -> None:
    await load(alice, [("SAVE 50% NOW", "-1.00"), ("SAVE 500 NOW", "-1.00"), ("A_BC", "-1.00")])
    for text, count in (("50%", 1), ("e%n", 0), ("a_b", 1), ("%%%", 0), ("___", 0)):
        shown = await alice.post("/api/rules/preview", json={"text": text})
        assert shown.json()["count"] == count, text


async def test_removing_the_category_removes_its_rules(alice: AsyncClient) -> None:
    await load(alice, PAYDIRECT)
    gambling = await make(alice, "Gambling")
    await add(alice, "paydirect", gambling)
    await add(alice, "tim", "giving")
    assert (await alice.delete(f"/api/categories/{gambling}")).status_code == 204
    assert [r["text"] for r in (await alice.get("/api/rules")).json()["rules"]] == ["tim"]
    assert await looks(alice, "paydirect") == [("uncategorized", "none")] * 4


async def test_rules_are_checked(alice: AsyncClient) -> None:
    for bad in (
        {"text": "ab", "category": "fees"},
        {"text": " a  ", "category": "fees"},
        {"text": "\u0301\u0301\u0301", "category": "fees"},
        {"text": "x" * 61, "category": "fees"},
        {"text": "paydirect", "category": "nonsense"},
        {"text": "paydirect", "category": "uncategorized"},
        {"text": "paydirect", "category": "fees", "leave_alone": [str(uuid.uuid4())] * 1_001},
    ):
        assert (await alice.post("/api/rules", json=bad)).status_code == 422, bad
    first = await add(alice, "Café  Noir", "dining", except_text="  ")
    assert first["except_text"] is None
    again = await alice.post("/api/rules", json={"text": "cafe noir", "category": "fees"})
    assert again.json()["error"]["code"] == "rule_taken"
    # A rule may keep its own words.
    same = await alice.put(
        f"/api/rules/{first['id']}", json={"text": "cafe noir", "category": "fees"}
    )
    assert same.json()["category"] == "fees"


async def test_there_is_a_limit_on_rules(alice: AsyncClient) -> None:
    for number in range(100):
        await add(alice, f"shop {number:03d}", "fees")
    more = await alice.post("/api/rules", json={"text": "one more", "category": "fees"})
    assert more.json()["error"]["code"] == "too_many_rules"


async def test_nobody_can_use_another_persons_rules(alice: AsyncClient, bob: AsyncClient) -> None:
    await load(alice, PAYDIRECT)
    await load(bob, PAYDIRECT)
    rule = await add(alice, "paydirect", "fees")
    theirs = (await rows(alice))[0]["id"]
    own = await make(alice, "Gambling")
    path, body = f"/api/rules/{rule['id']}", {"text": "paydirect", "category": "giving"}
    for refused in (
        await bob.put(path, json=body),
        await bob.delete(path),
        await bob.post("/api/rules/preview", json={"text": "tim", "rule_id": rule["id"]}),
        await bob.post("/api/rules", json={**body, "leave_alone": [theirs]}),
        await bob.post("/api/rules", json={**body, "category": own}),
        await undo(bob, str(rule["id"])),
    ):
        assert refused.status_code == 404
    assert (await bob.get("/api/rules")).json() == {"rules": []}
    assert set(await looks(bob, "paydirect")) == {("uncategorized", "none")}
    assert set(await looks(alice, "paydirect")) == {("fees", "text")}
