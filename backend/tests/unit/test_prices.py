from datetime import date, timedelta
from decimal import Decimal

import pytest

from affordly.domain.prices import Chart, Update, choices, follow, listings_for
from affordly.quotes import QuotesDown, read_chart

THEN, NOW = date(2026, 12, 4), date(2026, 12, 28)


def chart(listing: str, then: str, now: str, currency: str = "CAD") -> Chart:
    return Chart(listing, currency, {THEN: Decimal(then), NOW: Decimal(now)})


def value(*charts: Chart, quantity: str = "10", cents: int = 20_000, usd: str = "1.40") -> object:
    return follow(
        charts,
        chart("USDCAD=X", usd, "1.50"),
        quantity=Decimal(quantity),
        value_cents=cents,
        priced_on=THEN + timedelta(days=1),
        as_of=NOW,
    )


def test_every_market_a_symbol_can_be_on() -> None:
    assert listings_for("VDY") == ["VDY.TO", "VDY.NE", "VDY.V", "VDY", "VDY-CAD"]
    assert listings_for("REI.UN")[0] == "REI-UN.TO"
    assert listings_for("REI.UN.TO") == ["REI-UN.TO"]
    assert listings_for("BRK.B")[3] == "BRK-B"


def test_the_listing_that_fits_what_you_told_us_is_followed() -> None:
    telus, att = chart("T.TO", "20.10", "19"), chart("T", "27", "28", "USD")
    assert value(telus, att) == Update("T.TO", 19_000, NOW, -1_100)
    assert value(telus, att, cents=37_800) == Update("T", 42_000, NOW, 4_200)


def test_nothing_is_better_than_a_guess() -> None:
    assert value(chart("A.TO", "30", "31")) is None
    assert value(chart("A.TO", "20", "31", "EUR")) is None
    assert value() is None
    # Two for one: the source now says it was at half the price all along.
    assert value(chart("A.TO", "10", "11")) is None
    # It stopped trading long ago.
    assert value(Chart("A.TO", "CAD", {THEN: Decimal(20)})) is None


def test_reading_the_source() -> None:
    body = b"""{"chart": {"result": [{
        "meta": {"currency": "CAD", "gmtoffset": -18000, "regularMarketPrice": 55.125,
                 "regularMarketTime": 1798491600},
        "timestamp": [1798209000, 1798295400],
        "indicators": {"quote": [{"close": [54.1, null]}]}}], "error": null}}"""
    read = read_chart("VDY.TO", body)
    assert read is not None
    assert list(read.closes.values()) == [Decimal("54.1"), Decimal("55.125")]
    assert read_chart("X", b'{"chart": {"result": null, "error": {"code": "Not Found"}}}') is None
    with pytest.raises(QuotesDown):
        read_chart("X", b"<html>")


def test_one_choice_for_each_company() -> None:
    telus, att = chart("T.TO", "20", "19"), chart("T", "27", "28", "USD")
    same = chart("T.NE", "20", "19.10")
    usd = chart("USDCAD=X", "1.4", "1.5")
    assert choices([telus, same, att], usd, NOW) == [("T.TO", 1_900), ("T", 4_200)]
    assert choices([att], None, NOW) == []
