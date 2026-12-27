"""Sorting many at once, and changing one without the others."""

import uuid
from collections.abc import Sequence

from httpx import AsyncClient, Response

from tests.integration.test_categories import make
from tests.integration.test_imports import request


def statement(rows: Sequence[tuple[str, str]], start: int = 1) -> str:
    """One row a day, so no two are the same."""
    lines = [
        f"2026-{1 + (start + place) // 28:02d}-{1 + (start + place) % 28:02d},{name},{amount}"
        for place, (name, amount) in enumerate(rows)
    ]
    return "\n".join(["Date,Description,Amount", *lines])


PAYDIRECT = [("PAYDIRECT*LUCKY", "-20.00")] * 3 + [
    ("PAYDIRECT*TICKETS", "-15.00"),
    ("TIM HORTONS", "-4.00"),
]


async def load(client: AsyncClient, rows: Sequence[tuple[str, str]], start: int = 1) -> None:
    saved = await client.post("/api/imports", json=request(statement(rows, start)))
    assert saved.status_code == 200, saved.text


async def rows(client: AsyncClient, search: str = "") -> list[dict[str, str]]:
    """Oldest first."""
    found = await client.get("/api/transactions", params={"search": search, "limit": 100})
    items: list[dict[str, str]] = found.json()["items"]
    return items[::-1]


async def looks(client: AsyncClient, search: str = "") -> list[tuple[str, str]]:
    return [(row["category"], row["category_source"]) for row in await rows(client, search)]


async def bulk(client: AsyncClient, category: str, **picked: object) -> Response:
    return await client.post("/api/transactions/bulk", json={"category": category, **picked})


async def undo(client: AsyncClient, change_id: str) -> Response:
    return await client.post(f"/api/transactions/bulk/{change_id}/undo")


async def test_everything_that_matches_moves_and_one_undo_restores_it(alice: AsyncClient) -> None:
    many = [(f"PAYDIRECT*{letter}{other}", "-5.00") for letter in "ABCDEFGHIJKL" for other in "XYZ"]
    await load(alice, [*many, ("TIM HORTONS", "-4.00")])
    await alice.patch(
        f"/api/transactions/{(await rows(alice, 'paydirect'))[4]['id']}/category",
        json={"category": "giving"},
    )
    before = await looks(alice)
    gambling = await make(alice, "Gambling")

    changed = await bulk(alice, gambling, filter={"search": "PayDirect"}, expected=36)
    assert changed.json()["updated"] == 36
    assert set(await looks(alice, "paydirect")) == {(gambling, "hand")}
    assert (await looks(alice, "tim"))[0] == ("dining", "rule")

    # The one they had set themselves came along, so say so.
    assert changed.json()["by_hand"] == 1

    undone = await undo(alice, changed.json()["change_id"])
    assert undone.json() == {"updated": 36}
    assert await looks(alice) == before
    assert (await undo(alice, changed.json()["change_id"])).status_code == 404


async def test_exceptions_and_other_filters_are_respected(alice: AsyncClient) -> None:
    await load(alice, PAYDIRECT)
    odd = (await rows(alice, "paydirect"))[1]
    account = (await alice.get("/api/accounts")).json()["accounts"][0]["id"]
    wanted = {
        "search": "paydirect",
        "month": "2026-01",
        "category": "uncategorized",
        "account_id": account,
    }
    changed = await bulk(alice, "fees", filter=wanted, expected=4, except_ids=[odd["id"]])
    assert changed.json()["updated"] == 3
    assert (await looks(alice, "paydirect"))[1] == ("uncategorized", "none")
    nothing = await bulk(alice, "fees", filter={**wanted, "month": "2025-01"}, expected=0)
    assert nothing.json()["updated"] == 0


async def test_a_list_that_changed_is_not_touched(alice: AsyncClient) -> None:
    await load(alice, PAYDIRECT)
    refused = await bulk(alice, "fees", filter={"search": "paydirect"}, expected=3)
    assert refused.status_code == 409
    assert refused.json()["error"]["message"] == "Your list just changed. Have another look."
    assert ("fees", "hand") not in await looks(alice)


async def test_picked_rows_never_change_again_by_themselves(alice: AsyncClient) -> None:
    await load(alice, PAYDIRECT)
    first = (await rows(alice, "paydirect"))[0]
    assert (await bulk(alice, "fees", ids=[first["id"]])).json()["updated"] == 1
    # Only that row, and nothing is remembered.
    assert await looks(alice, "lucky") == [("fees", "hand"), *[("uncategorized", "none")] * 2]
    await load(alice, [("PAYDIRECT*LUCKY", "-1.00")], start=40)
    assert (await looks(alice, "lucky"))[-1] == ("uncategorized", "none")


async def test_undo_leaves_rows_changed_since_then(alice: AsyncClient) -> None:
    await load(alice, PAYDIRECT)
    first, *_ = await rows(alice, "paydirect")
    change = (await bulk(alice, "fees", filter={"search": "paydirect"}, expected=4)).json()
    await alice.patch(f"/api/transactions/{first['id']}/category", json={"category": "giving"})
    assert (await undo(alice, change["change_id"])).json() == {"updated": 3}
    assert await looks(alice, "paydirect") == [
        ("giving", "hand"),
        *[("uncategorized", "none")] * 3,
    ]


async def test_undo_goes_back_one_change_at_a_time(alice: AsyncClient) -> None:
    await load(alice, PAYDIRECT)
    picked = {"filter": {"search": "lucky"}, "expected": 3}
    older = (await bulk(alice, "fees", **picked)).json()["change_id"]
    newer = (await bulk(alice, "giving", **picked)).json()["change_id"]
    assert (await undo(alice, older)).status_code == 404
    await undo(alice, newer)
    assert set(await looks(alice, "lucky")) == {("fees", "hand")}


async def test_an_entry_typed_again_is_not_undone(alice: AsyncClient) -> None:
    await load(alice, PAYDIRECT)
    typed = {
        "account_id": (await rows(alice))[0]["account_id"],
        "posted_on": "2026-02-20",
        "description": "Corner store",
        "amount_cents": -500,
        "category": "dining",
    }
    entry = (await alice.post("/api/transactions", json=typed)).json()["id"]
    lucky = (await rows(alice, "lucky"))[0]["id"]
    change = (await bulk(alice, "fees", ids=[entry, lucky])).json()["change_id"]
    await alice.put(f"/api/transactions/{entry}", json={**typed, "category": "groceries"})
    assert (await undo(alice, change)).json() == {"updated": 1}
    assert await looks(alice, "corner") == [("groceries", "hand")]


async def test_sorting_shops_remembers_them_until_undone(alice: AsyncClient) -> None:
    await load(alice, PAYDIRECT)
    shops = (await alice.get("/api/transactions/unsorted")).json()["shops"]
    ids = [shop["transaction_id"] for shop in shops]
    assert len(ids) == 2
    change = (await bulk(alice, "entertainment", ids=ids, remember_shops=True)).json()
    assert change["updated"] == 4
    assert (await alice.get("/api/transactions/unsorted")).json()["shops"] == []
    await load(alice, [("PAYDIRECT*TICKETS", "-9.00")], start=40)
    assert (await looks(alice, "tickets"))[-1] == ("entertainment", "user")

    await undo(alice, change["change_id"])
    assert set(await looks(alice, "paydirect")) == {("uncategorized", "none")}
    assert (await alice.get("/api/me/export")).json()["merchant_choices"] == []


async def test_an_answer_the_shop_already_has_stays(alice: AsyncClient) -> None:
    await load(alice, PAYDIRECT)
    tickets, coffee = (await rows(alice))[-2:]
    await alice.patch(f"/api/transactions/{coffee['id']}/category", json={"category": "giving"})
    change = await bulk(alice, "fees", ids=[tickets["id"], coffee["id"]], remember_shops=True)
    await load(alice, [("TIM HORTONS", "-9.00")], start=40)
    assert (await looks(alice, "tim"))[-1] == ("giving", "user")
    await undo(alice, change.json()["change_id"])
    assert await looks(alice, "tim") == [("giving", "hand"), ("giving", "user")]


async def test_the_second_change_to_a_shop_is_for_one_row(alice: AsyncClient) -> None:
    await load(alice, PAYDIRECT)
    first, second, _ = await rows(alice, "lucky")
    path = "/api/transactions/{}/category"
    all_of_it = await alice.patch(path.format(first["id"]), json={"category": "fees"})
    assert all_of_it.json() == {"updated": 3, "scope": "shop", "others": 0, "had_rule": False}

    only_one = await alice.patch(path.format(second["id"]), json={"category": "giving"})
    # The first was set by hand, so only the third could follow.
    assert only_one.json() == {"updated": 1, "scope": "one", "others": 1, "had_rule": False}
    assert [category for category, _ in await looks(alice, "lucky")] == ["fees", "giving", "fees"]

    rest = await alice.patch(
        path.format(second["id"]), json={"category": "giving", "scope": "shop"}
    )
    assert rest.json() == {"updated": 1, "scope": "shop", "others": 0, "had_rule": False}
    assert await looks(alice, "lucky") == [("fees", "hand"), ("giving", "hand"), ("giving", "user")]


async def test_one_row_can_be_picked_from_the_start(alice: AsyncClient) -> None:
    await load(alice, PAYDIRECT)
    first = (await rows(alice, "tim"))[0]
    path = f"/api/transactions/{first['id']}/category"
    changed = await alice.patch(path, json={"category": "giving", "scope": "one"})
    assert changed.json() == {"updated": 1, "scope": "one", "others": 0, "had_rule": False}
    assert (await alice.get("/api/me/export")).json()["merchant_choices"] == []


async def test_bad_or_borrowed_picks_are_refused(alice: AsyncClient, bob: AsyncClient) -> None:
    await load(alice, PAYDIRECT)
    await load(bob, PAYDIRECT)
    theirs, mine = (await rows(alice))[0]["id"], (await rows(bob))[0]["id"]
    change = (await bulk(alice, "fees", ids=[theirs])).json()["change_id"]
    own = await make(alice, "Gambling")
    everything = {"filter": {}, "expected": 5}
    for refused in (
        await bulk(bob, "fees", ids=[mine, theirs]),
        await bulk(bob, "fees", **everything, except_ids=[theirs]),
        await bulk(bob, own, ids=[mine]),
        await undo(bob, change),
        await undo(bob, str(uuid.uuid4())),
    ):
        assert refused.status_code == 404
    assert "hand" not in {source for _, source in await looks(bob)}
    for wrong in (
        {},
        {"ids": []},
        {"ids": [mine], **everything},
        {"filter": {}},
        {"ids": [mine] * 1_001},
        {**everything, "except_ids": [mine] * 1_001},
    ):
        assert (await bulk(bob, "fees", **wrong)).status_code == 422
    assert (await bulk(bob, "fees", **everything)).json()["updated"] == 5
    assert (await looks(alice))[1] == ("uncategorized", "none")


async def test_unknown_shops_come_with_guesses_and_a_word_to_make_a_rule_of(
    alice: AsyncClient,
) -> None:
    rows = [
        ("2026-03-01", "PAYDIRECT*KESTREL", "-20.00"),
        ("2026-03-02", "PAYDIRECT*LUMEN", "-10.00"),
        ("2026-03-03", "PAYDIRECT*OAKEN", "-5.00"),
        ("2026-03-04", "KABOB HUT", "-14.00"),
    ]
    csv = "Date,Description,Amount\n" + "\n".join(map(",".join, rows)) + "\n"
    assert (await alice.post("/api/imports", json=request(csv))).status_code == 200
    found = (await alice.get("/api/transactions/unsorted")).json()
    assert found["shared_words"] == [{"text": "paydirect", "shops": 3}]
    assert {shop["description"]: shop["suggested"] for shop in found["shops"]}["KABOB HUT"] == (
        "dining"
    )
