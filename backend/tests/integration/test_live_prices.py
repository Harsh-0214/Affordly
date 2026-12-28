from datetime import date, datetime, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

import pytest
from httpx import AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from affordly.domain.prices import Chart
from affordly.quotes import FakeQuotes, QuotesDown


def body(*holdings: tuple[str, str | None, int]) -> dict[str, object]:
    return {
        "account_name": "TFSA",
        "account_kind": "tfsa",
        "holdings": [
            {"symbol": symbol, "quantity": quantity, "value_cents": cents, "cost_cents": 30_000}
            for symbol, quantity, cents in holdings
        ],
    }


async def held(client: AsyncClient) -> dict[str, tuple[int, str | None]]:
    [account] = (await client.get("/api/investments")).json()["accounts"]
    return {h["symbol"]: (h["value_cents"], h["listing"]) for h in account["holdings"]}


async def refresh(client: AsyncClient) -> int:
    answer = await client.post("/api/investments/prices")
    assert answer.status_code == 200, answer.text
    updated: int = answer.json()["updated"]
    return updated


async def days_go_by(db: AsyncSession) -> None:
    await db.execute(text("UPDATE holding SET priced_on = priced_on - 3, checked_at = NULL"))
    await db.execute(text("UPDATE account SET balance_updated_on = balance_updated_on - 3"))
    await db.commit()


@pytest.fixture(autouse=True)
def new_price_is_out(monkeypatch: pytest.MonkeyPatch) -> None:
    async def chart(self: FakeQuotes, listing: str, since: date) -> Chart | None:
        found = await original(self, listing, since)
        if found is None:
            return None
        latest = max(found.closes)
        moved = {day: found.closes[latest] for day in sorted(found.closes)[-3:]}
        return Chart(found.listing, found.currency, {**found.closes, **moved})

    original = FakeQuotes.chart
    monkeypatch.setattr(FakeQuotes, "chart", chart)


async def test_holdings_follow_their_price(
    alice: AsyncClient, bob: AsyncClient, db: AsyncSession
) -> None:
    mine = body(
        ("XEQT", "10", 40_000), ("VOO", "1", 70_000), ("MYSTERY", "5", 900), ("CASH", None, 5_000)
    )
    await alice.put("/api/investments", json=mine)
    await bob.put("/api/investments", json=body(("XEQT", "1", 4_000)))
    await days_go_by(db)
    assert await refresh(alice) == 3
    assert await held(alice) == {
        "XEQT": (42_000, "XEQT.TO"),
        "VOO": (71_400, "VOO"),
        "MYSTERY": (900, ""),
        "CASH": (5_000, None),
    }
    [account] = (await alice.get("/api/investments")).json()["accounts"]
    assert account["balance_cents"] == 119_300
    moved = {h["symbol"]: h["day_change_cents"] for h in account["holdings"]}
    assert moved == {"XEQT": 0, "VOO": 0, "MYSTERY": None, "CASH": None}
    assert await held(bob) == {"XEQT": (4_000, None)}
    # Looked up a moment ago.
    assert await refresh(alice) == 0


async def test_buying_more_only_needs_the_number_of_shares(
    alice: AsyncClient, db: AsyncSession
) -> None:
    await alice.put("/api/investments", json=body(("XEQT", "10", 40_000)))
    await days_go_by(db)
    await refresh(alice)
    await alice.put("/api/investments", json=body(("XEQT", "15", 42_000)))
    assert (await held(alice))["XEQT"][0] == 63_000


async def test_a_balance_that_was_typed_later_stays(alice: AsyncClient, db: AsyncSession) -> None:
    await alice.put("/api/investments", json=body(("XEQT", "10", 40_000)))
    await days_go_by(db)
    [account] = (await alice.get("/api/investments")).json()["accounts"]
    await db.execute(
        text("UPDATE account SET balance_cents = 50000, balance_updated_on = current_date")
    )
    await db.commit()
    assert await refresh(alice) == 1
    [account] = (await alice.get("/api/investments")).json()["accounts"]
    assert account["balance_cents"] == 50_000


async def test_silence_changes_nothing(
    alice: AsyncClient, db: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def silent(self: FakeQuotes, listing: str, since: date) -> Chart | None:
        raise QuotesDown

    monkeypatch.setattr(FakeQuotes, "chart", silent)
    await alice.put("/api/investments", json=body(("XEQT", "10", 40_000)))
    await days_go_by(db)
    assert await refresh(alice) == 0
    assert await held(alice) == {"XEQT": (40_000, None)}


async def test_a_price_can_be_looked_up_before_saving(alice: AsyncClient) -> None:
    async def prices(symbol: str) -> list[tuple[str, int]]:
        answer = await alice.get(f"/api/investments/prices/{symbol}")
        assert answer.status_code == 200, answer.text
        return [(choice["listing"], choice["price_cents"]) for choice in answer.json()["choices"]]

    assert await prices("xeqt") == [("XEQT.TO", 4_200)]
    assert await prices("T") == [("T.TO", 1_900), ("T", 3_920)]
    assert await prices("NOPE") == []
    assert (await alice.get("/api/investments/prices/a%20b")).status_code == 422


async def test_the_us_dollar_rate_is_looked_up(
    alice: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def silent(self: FakeQuotes, listing: str, since: date) -> Chart | None:
        raise QuotesDown

    assert (await alice.get("/api/investments/usd-rate")).json() == {"rate": 1.4}
    monkeypatch.setattr(FakeQuotes, "chart", silent)
    assert (await alice.get("/api/investments/usd-rate")).json() == {"rate": None}


async def test_the_last_day_and_the_line_over_time(
    alice: AsyncClient, bob: AsyncClient, db: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def two_days(self: FakeQuotes, listing: str, since: date) -> Chart | None:
        if listing != "XEQT.TO":
            return None
        today = datetime.now(ZoneInfo("America/Toronto")).date()
        return Chart(
            listing,
            "CAD",
            {today - timedelta(days=count): Decimal(price) for count, price in prices.items()},
        )

    prices = {4: "40", 1: "42", 0: "41"}
    monkeypatch.setattr(FakeQuotes, "chart", two_days)
    await alice.put("/api/investments", json=body(("XEQT", "10", 40_000)))
    await db.execute(text("UPDATE balance_record SET as_of = as_of - 3"))
    await days_go_by(db)
    await refresh(alice)
    found = (await alice.get("/api/investments")).json()
    [holding] = found["accounts"][0]["holdings"]
    assert holding["day_change_cents"] == -1_000
    assert [point["cents"] for point in found["history"]] == [40_000, 41_000]
    assert (await bob.get("/api/investments")).json()["history"] == []
