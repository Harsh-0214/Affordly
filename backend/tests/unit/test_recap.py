from datetime import date

from affordly.domain.categories import Category
from affordly.domain.ledger import Entry
from affordly.domain.periods import Month
from affordly.domain.recap import Recap, RecapKind, month_recap
from affordly.domain.spending import monthly_totals


def entry(day: str, cents: int, category: str, shop: str = "SHOP") -> Entry:
    return Entry("a", date.fromisoformat(day), shop, cents, category)


def month(number: int, dining: int, shopping: int = 10_000, pay: int = 300_000) -> list[Entry]:
    start = f"2026-{number:02d}"
    return [
        entry(f"{start}-01", pay, Category.PAY),
        entry(f"{start}-02", -150_000, Category.HOUSING),
        entry(f"{start}-10", -dining, Category.DINING),
        entry(f"{start}-28", -shopping, Category.SHOPPING),
    ]


def recap(entries: list[Entry], wanted: Month | None = None) -> Recap | None:
    return month_recap(entries, monthly_totals(entries), wanted)


def said(found: Recap | None) -> dict[RecapKind, dict[str, int | str]]:
    assert found
    return {line.kind: {fact.id: fact.value for fact in line.facts} for line in found.lines}


THREE = [*month(1, 20_000), *month(2, 20_000), *month(3, 30_000, 4_000)]


def test_what_went_well_and_what_crept_up() -> None:
    found = recap(THREE)
    lines = said(found)
    assert lines[RecapKind.WIN] == {"category": "shopping", "less": 6_000, "now": 4_000}
    assert lines[RecapKind.CREPT_UP] == {"category": "dining", "now": 30_000, "more": 10_000}
    assert lines[RecapKind.QUIET_DAYS] == {"days": 28}
    assert found
    assert found.totals.kept_cents == 116_000
    assert found.try_category == Category.DINING
    assert found.months == [Month(2026, 1), Month(2026, 2), Month(2026, 3)]


def test_the_month_still_going_waits_for_its_end() -> None:
    entries = [*THREE, entry("2026-04-03", -1_000, Category.DINING)]
    found = recap(entries)
    assert found
    assert found.totals.month == Month(2026, 3)
    assert recap(entries, Month(2026, 4)) is None
    assert recap(entries, Month(2025, 1)) is None
    assert recap([]) is None


def test_the_first_month_has_nothing_to_compare_with() -> None:
    found = recap(THREE, Month(2026, 1))
    assert set(said(found)) == {RecapKind.QUIET_DAYS}
    assert found
    assert found.try_category == Category.DINING


def test_nothing_at_all_on_a_category_is_a_win() -> None:
    entries = [*month(1, 20_000), *month(2, 20_000)]
    entries = [e for e in entries if e.posted_on != date(2026, 2, 10)]
    assert said(recap(entries))[RecapKind.WIN] == {"category": "dining", "less": 20_000}


def test_later_rent_is_not_a_win() -> None:
    entries = [*month(1, 20_000), *month(2, 20_000)]
    entries = [e for e in entries if e.posted_on != date(2026, 2, 2)]
    assert RecapKind.WIN not in said(recap(entries))


def test_a_regular_is_a_cafe_and_never_a_habit_we_know_nothing_about() -> None:
    def visits(category: str) -> list[Entry]:
        days = [entry(f"2026-01-{day}", -500, category, "KESTREL") for day in (12, 13, 14, 15)]
        return [*month(1, 20_000), *days]

    assert said(recap(visits(Category.DINING)))[RecapKind.REGULAR] == {
        "merchant": "KESTREL",
        "count": 4,
        "spent": 2_000,
    }
    assert RecapKind.REGULAR not in said(recap(visits("own_0123456789abcdef")))
