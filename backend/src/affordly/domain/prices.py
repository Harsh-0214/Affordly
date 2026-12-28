"""Following the price of a holding, without ever following the wrong company.

The same letters can mean different things on different exchanges. A listing is only followed when
its price, on the day the person told us what they had, fits what they told us. The same check
notices a share split or a changed number of shares later on.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal

CANADIAN = ("TO", "NE", "V", "CN")
CURRENCIES = ("CAD", "USD")
USD_RATE = "USDCAD=X"
FARTHEST = Decimal("0.10")
"""How far a price may be from what the person told us. Prices move during a day."""
SAME_SHARE = Decimal("0.03")
QUIET_DAYS = 10
"""Weekends and holidays have no price. Longer than this without one means it stopped trading."""


@dataclass(frozen=True)
class Chart:
    """What one share cost at the end of each day, and what it costs now."""

    listing: str
    currency: str
    closes: Mapping[date, Decimal]

    def on(self, day: date) -> Decimal | None:
        days = [known for known in self.closes if day - timedelta(days=QUIET_DAYS) <= known <= day]
        return self.closes[max(days)] if days else None


@dataclass(frozen=True)
class Update:
    listing: str
    value_cents: int
    traded_on: date
    change_cents: int | None
    """How much that day moved it. None without a day before it."""


def listings_for(symbol: str) -> list[str]:
    """Every listing this symbol could mean: Canada first, then the US, then a coin."""
    base, _, ending = symbol.rpartition(".")
    if base and ending in CANADIAN:
        return [f"{base.replace('.', '-')}.{ending}"]
    plain = symbol.replace(".", "-")
    return [*(f"{plain}.{market}" for market in CANADIAN[:3]), plain, f"{plain}-CAD"]


def _cents(price: Decimal, quantity: Decimal, rate: Decimal) -> int:
    return int((price * quantity * rate * 100).quantize(Decimal(1), ROUND_HALF_UP))


def _worth(chart: Chart, quantity: Decimal, day: date, usd: Chart | None) -> int | None:
    rate: Decimal | None = Decimal(1)
    if chart.currency == "USD":
        rate = usd.on(day) if usd else None
    price = chart.on(day)
    if price is None or rate is None or chart.currency not in CURRENCIES:
        return None
    return _cents(price, quantity, rate)


def follow(
    charts: Sequence[Chart],
    usd: Chart | None,
    *,
    quantity: Decimal,
    value_cents: int,
    priced_on: date,
    as_of: date,
) -> Update | None:
    """What the holding is worth now, by the listing that fits best. None when none of them does."""
    best: tuple[Decimal, Chart] | None = None
    for chart in charts:
        then = _worth(chart, quantity, priced_on, usd)
        if then is None or value_cents <= 0:
            continue
        gap = abs(Decimal(then - value_cents)) / value_cents
        if gap <= FARTHEST and (best is None or gap < best[0]):
            best = (gap, chart)
    if best is None:
        return None
    chart = best[1]
    worth = _worth(chart, quantity, as_of, usd)
    if not worth:
        return None
    *earlier, traded_on = sorted(day for day in chart.closes if day <= as_of)
    before = _worth(chart, quantity, earlier[-1], usd) if earlier else None
    change = None if before is None else worth - before
    return Update(chart.listing, worth, traded_on, change)


def choices(charts: Sequence[Chart], usd: Chart | None, as_of: date) -> list[tuple[str, int]]:
    """The price of one share by listing, once for each company.

    A share costs about the same on every exchange, so a price that is far off is something else.
    """
    found: list[tuple[str, int]] = []
    for chart in charts:
        price = _worth(chart, Decimal(1), as_of, usd)
        if price and all(abs(price - known) > known * SAME_SHARE for _, known in found):
            found.append((chart.listing, price))
    return found
