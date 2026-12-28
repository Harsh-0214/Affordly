"""Where share prices come from. Only the symbol is ever sent, never anything about a person."""

import asyncio
import logging
from collections.abc import Mapping
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from typing import Protocol
from urllib.parse import quote

import httpx
from pydantic import BaseModel, ValidationError

from affordly.domain.prices import Chart

logger = logging.getLogger("affordly")

SOURCE = "https://query1.finance.yahoo.com/v8/finance/chart/"
AT_ONCE = 6
TIMEOUT_SECONDS = 8


class QuotesDown(Exception):
    """The source did not answer. This says nothing about whether the listing exists."""


class Quotes(Protocol):
    async def chart(self, listing: str, since: date) -> Chart | None:
        """Prices since that day, or None when there is no such listing."""


class _Meta(BaseModel):
    currency: str | None = None
    gmtoffset: int = 0
    regularMarketPrice: Decimal | None = None
    regularMarketTime: int | None = None


class _Closes(BaseModel):
    close: list[Decimal | None] = []


class _Indicators(BaseModel):
    quote: list[_Closes] = []


class _Result(BaseModel):
    meta: _Meta
    timestamp: list[int] = []
    indicators: _Indicators


class _Chart(BaseModel):
    result: list[_Result] | None = None


class _Answer(BaseModel):
    chart: _Chart


def read_chart(listing: str, body: bytes) -> Chart | None:
    try:
        results = _Answer.model_validate_json(body).chart.result
    except ValidationError as exc:
        raise QuotesDown from exc
    if not results or results[0].meta.currency is None:
        return None
    [result, *_] = results
    meta = result.meta

    def day(seconds: int) -> date:
        # Midnight comes at another moment in Toronto than in London.
        return datetime.fromtimestamp(seconds + meta.gmtoffset, UTC).date()

    prices = result.indicators.quote[0].close if result.indicators.quote else []
    closes = {
        day(seconds): price
        for seconds, price in zip(result.timestamp, prices, strict=False)
        if price is not None and price > 0
    }
    if meta.regularMarketPrice and meta.regularMarketTime:
        closes[day(meta.regularMarketTime)] = meta.regularMarketPrice
    return Chart(listing, meta.currency or "", closes) if closes else None


class YahooQuotes:
    def __init__(self) -> None:
        self._free = asyncio.Semaphore(AT_ONCE)

    async def chart(self, listing: str, since: date) -> Chart | None:
        start = datetime(since.year, since.month, since.day, tzinfo=UTC)
        try:
            async with self._free, httpx.AsyncClient(timeout=TIMEOUT_SECONDS) as client:
                answer = await client.get(
                    SOURCE + quote(listing, safe=""),
                    params={
                        "period1": int(start.timestamp()),
                        "period2": int((datetime.now(UTC) + timedelta(days=1)).timestamp()),
                        "interval": "1d",
                    },
                    headers={"User-Agent": "Mozilla/5.0 (compatible; price-check)"},
                )
        except httpx.HTTPError as exc:
            logger.warning("Prices are out of reach: %s", type(exc).__name__)
            raise QuotesDown from exc
        if answer.status_code == httpx.codes.NOT_FOUND:
            return None
        if answer.status_code != httpx.codes.OK:
            logger.warning("Prices were refused with status %s", answer.status_code)
            raise QuotesDown
        return read_chart(listing, answer.content)


class FakeQuotes:
    """For tests: a few listings that were at one price until today."""

    PRICES: Mapping[str, tuple[str, str, str]] = {
        "XEQT.TO": ("CAD", "40.00", "42.00"),
        "VOO": ("USD", "500.00", "510.00"),
        "USDCAD=X": ("CAD", "1.40", "1.40"),
        "T.TO": ("CAD", "20.00", "19.00"),
        "T": ("USD", "27.00", "28.00"),
    }

    async def chart(self, listing: str, since: date) -> Chart | None:
        if listing not in self.PRICES:
            return None
        currency, before, now = self.PRICES[listing]
        # The person's own day can be one behind or ahead of the one here.
        last = datetime.now(UTC).date() + timedelta(days=1)
        closes = {
            since + timedelta(days=count): Decimal(before) for count in range((last - since).days)
        }
        return Chart(listing, currency, closes | {last: Decimal(now)})
