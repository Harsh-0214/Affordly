from datetime import date

from affordly.domain.categories import Category
from affordly.domain.facts import FactKind, fact_text
from affordly.domain.ledger import Entry
from affordly.domain.spending import every_month
from affordly.domain.year_recap import YearKind, YearRecap, year_recap


def entry(day: str, cents: int, category: str, shop: str = "SHOP") -> Entry:
    return Entry("a", date.fromisoformat(day), shop, cents, category)


def months(year: int, count: int, dining: int, rent: int = 100_000) -> list[Entry]:
    return [
        row
        for number in range(1, count + 1)
        for row in (
            entry(f"{year}-{number:02d}-01", 300_000 + number, Category.PAY),
            entry(f"{year}-{number:02d}-02", -rent, Category.HOUSING),
            entry(f"{year}-{number:02d}-28", -dining, Category.DINING, "CAFE"),
        )
    ]


def recap(entries: list[Entry], year: int | None = None) -> YearRecap | None:
    return year_recap(entries, every_month(entries), year)


def said(found: YearRecap | None) -> dict[YearKind, dict[str, int | str]]:
    assert found
    return {line.kind: {fact.id: fact.value for fact in line.facts} for line in found.lines}


def test_a_whole_year() -> None:
    found = recap(months(2025, 12, 20_000))
    lines = said(found)
    assert found
    assert (found.year, found.years, found.is_whole) == (2025, [2025], True)
    assert found.out_cents == 12 * 120_000
    assert found.in_cents == 12 * 300_000 + 78
    assert lines[YearKind.BEST_MONTH] == {"month": "2025-12", "kept": 180_012}
    assert lines[YearKind.BIGGEST_SLICE] == {
        "category": "housing",
        "spent": 1_200_000,
        "average": 100_000,
    }
    assert lines[YearKind.REGULAR] == {"merchant": "CAFE", "count": 12, "spent": 240_000}
    assert lines[YearKind.QUIET_DAYS] == {"days": 365 - 24}
    # There is no year before to compare with.
    assert not lines.keys() & {YearKind.WIN, YearKind.CREPT_UP}


def test_against_the_year_before() -> None:
    entries = [*months(2025, 12, 40_000), *months(2026, 4, 20_000, rent=130_000)]
    lines = said(recap(entries))
    assert lines[YearKind.WIN] == {"category": "dining", "change": 20_000}
    assert lines[YearKind.CREPT_UP] == {"category": "housing", "change": 30_000}


def test_too_little_to_look_back_on() -> None:
    assert recap([]) is None
    assert recap(months(2026, 2, 10_000)) is None
    # The fourth month is still going, so it does not count.
    going = [*months(2026, 3, 10_000), entry("2026-04-03", -999, Category.DINING)]
    found = recap(going)
    assert found
    assert len(found.months) == 3
    assert not found.is_whole
    assert found.out_cents == 330_000
    assert recap(going, 2025) is None


def test_a_year_without_anything_kept_has_no_star() -> None:
    assert YearKind.BEST_MONTH not in said(recap(months(2026, 3, 250_000)))


def test_a_month_reads_as_words() -> None:
    found = recap(months(2025, 3, 1_000))
    assert found
    star = found.lines[0].facts[0]
    assert (star.kind, fact_text(star)) == (FactKind.MONTH, "March 2025")
