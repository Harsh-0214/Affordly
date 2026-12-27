"""A shop can pay someone and sell them lunch, so it has one answer for each."""

import subprocess
import sys
from typing import Literal

import pytest
from httpx import AsyncClient
from sqlalchemy import text

from affordly.db import get_engine
from tests.integration.conftest import BACKEND
from tests.integration.test_bulk import bulk, load, looks, rows, undo

KAFE = [("BOSS KAFE", "50.00"), ("BOSS KAFE", "70.00"), *[("BOSS KAFE", "-5.00")] * 4]

type Route = Literal["button", "bulk"]


async def answer(client: AsyncClient, place: int, category: str, route: Route) -> dict[str, object]:
    """Answer for the shop from one of its rows, as Sort the rest does."""
    key = (await rows(client, "boss"))[place]["id"]
    if route == "bulk":
        done = await bulk(client, category, ids=[key], remember_shops=True)
    else:
        path = f"/api/transactions/{key}/category"
        done = await client.patch(path, json={"category": category, "scope": "shop"})
    assert done.status_code == 200, done.text
    body: dict[str, object] = done.json()
    return body


async def found(client: AsyncClient) -> list[str]:
    return [category for category, _ in await looks(client, "boss")]


@pytest.mark.parametrize("route", ["button", "bulk"])
@pytest.mark.parametrize("deposit_first", [True, False])
async def test_both_answers_hold(alice: AsyncClient, route: Route, deposit_first: bool) -> None:
    await load(alice, KAFE)
    if deposit_first:
        await answer(alice, 0, "income", "button")
        assert await found(alice) == ["income"] * 2 + ["uncategorized"] * 4
        assert (await answer(alice, 2, "dining", route))["updated"] == 4
    else:
        await answer(alice, 2, "dining", route)
        await answer(alice, 0, "income", route)
    expected = ["income"] * 2 + ["dining"] * 4
    assert await found(alice) == expected
    await load(alice, [("BOSS KAFE", "80.00"), ("BOSS KAFE", "-6.00")], start=40)
    assert await found(alice) == [*expected, "income", "dining"]
    kept = (await alice.get("/api/me/export")).json()["merchant_choices"]
    assert {(choice["is_money_in"], choice["category"]) for choice in kept} == {
        (True, "income"),
        (False, "dining"),
    }


async def test_undo_takes_back_only_its_own_direction(alice: AsyncClient) -> None:
    await load(alice, KAFE)
    await answer(alice, 0, "income", "button")
    change = await answer(alice, 2, "dining", "bulk")
    await undo(alice, str(change["change_id"]))
    assert await found(alice) == ["income"] * 2 + ["uncategorized"] * 4


async def test_a_refund_follows_the_shop_and_can_answer_for_it(alice: AsyncClient) -> None:
    await load(alice, KAFE)
    await answer(alice, 2, "shopping", "button")
    assert await found(alice) == ["shopping"] * 6
    # Said the other way around, starting from the money back.
    await answer(alice, 0, "income", "button")
    await answer(alice, 0, "dining", "button")
    assert await found(alice) == ["dining", "dining", "shopping", "dining", "dining", "dining"]


@pytest.mark.parametrize("route", ["button", "bulk"])
async def test_money_in_picked_for_a_purchase_still_settles_the_shop(
    alice: AsyncClient, route: Route
) -> None:
    await load(alice, KAFE)
    assert (await answer(alice, 2, "income", route))["updated"] == 4
    assert await found(alice) == ["income"] * 6
    assert (await alice.get("/api/transactions/unsorted")).json() == {"shops": []}


async def test_the_offer_counts_only_rows_that_would_follow(alice: AsyncClient) -> None:
    await load(alice, KAFE)
    await answer(alice, 0, "income", "button")
    await answer(alice, 2, "dining", "button")
    items = await rows(alice, "boss")
    one = await alice.patch(
        f"/api/transactions/{items[3]['id']}/category", json={"category": "giving"}
    )
    assert one.json() == {"updated": 1, "scope": "one", "others": 2, "had_rule": False}
    one = await alice.patch(
        f"/api/transactions/{items[1]['id']}/category", json={"category": "pay"}
    )
    assert one.json() == {"updated": 1, "scope": "one", "others": 0, "had_rule": False}


async def test_the_migration_goes_up_and_down(alice: AsyncClient) -> None:
    await load(alice, KAFE)
    await answer(alice, 0, "income", "button")
    await answer(alice, 2, "dining", "button")
    choices = "select merchant_key, category from merchant_rule order by category"

    async def migrate(*command: str) -> list[tuple[str, str]]:
        await get_engine().dispose()
        subprocess.run(  # noqa: S603
            [sys.executable, "-m", "alembic", *command], cwd=BACKEND, check=True
        )
        async with get_engine().connect() as connection:
            return [(row[0], row[1]) for row in await connection.execute(text(choices))]

    try:
        # Only one fits, and the one for purchases covers more.
        assert await migrate("downgrade", "9d2f6b1c7e40") == [("BOSS KAFE", "dining")]
        async with get_engine().begin() as connection:
            await connection.execute(
                text(
                    "insert into merchant_rule (user_id, merchant_key, category, source)"
                    " select user_id, 'ACME', 'pay', 'user' from merchant_rule"
                )
            )
    finally:
        await migrate("upgrade", "head")
    async with get_engine().connect() as connection:
        after = await connection.execute(
            text("select merchant_key, is_money_in from merchant_rule order by merchant_key")
        )
        assert [tuple(row) for row in after] == [("ACME", True), ("BOSS KAFE", False)]
