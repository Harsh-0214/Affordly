"""Good buys and regrets, and what the regrets have in common."""

from datetime import date, timedelta

from affordly.domain.categories import ESSENTIAL, Category
from affordly.domain.facts import fill_in
from affordly.domain.goals import Goal
from affordly.domain.ledger import Entry, Rating
from affordly.domain.sides import Judge, Pattern, PatternKind, Side, look_back, well_spent
from affordly.domain.worth import Opinion

SUNDAY = date(2026, 5, 31)
NOBODY = Judge({}, ESSENTIAL)


def bought(
    ago: int,
    cents: int,
    shop: str = "CAFE",
    category: str = Category.DINING,
    verdict: Rating | None = Rating.BAD,
) -> Entry:
    return Entry("card", SUNDAY - timedelta(days=ago), shop, -cents, category, None, verdict)


def pay(ago: int) -> Entry:
    return Entry("bank", SUNDAY - timedelta(days=ago), "WORK", 200_000, Category.PAY)


def says(pattern: Pattern) -> str:
    text = "".join(f"{{{s.fact}}}" if s.fact else s.text or "" for s in pattern.segments)
    return fill_in(text, pattern.facts)


def kinds(*entries: Entry) -> list[PatternKind]:
    return [pattern.kind for pattern in look_back(entries, NOBODY).patterns]


def test_the_purchase_wins_then_the_shop_then_the_category() -> None:
    judge = Judge({"CAFE": Opinion.KEEP, "TOYS": Opinion.CUT}, ESSENTIAL)
    assert judge.side("CAFE", Category.DINING, None) is Side.GOOD
    assert judge.side("CAFE", Category.DINING, "bad") is Side.BAD
    assert judge.side("TOYS", Category.SHOPPING, None) is Side.BAD
    assert judge.side("SHOP", Category.GROCERIES, None) is Side.NEED
    assert judge.side("SHOP", Category.GROCERIES, "bad") is Side.BAD
    assert judge.side("SHOP", Category.SHOPPING, None) is Side.OPEN
    assert judge.side("SHOP", Category.UNCATEGORIZED, None) is Side.OPEN
    assert judge.side("WORK", Category.PAY, "good") is None


def test_every_dollar_spent_is_on_one_side() -> None:
    report = look_back(
        [
            bought(0, 1_000),
            bought(1, 2_000, verdict=Rating.GOOD),
            bought(2, 4_000, verdict=None),
            bought(3, 8_000, "STORE", Category.GROCERIES, None),
            bought(4, -500),
            pay(5),
        ],
        NOBODY,
    )
    [month] = report.months
    total = month.total
    assert (total.need_cents, total.good_cents) == (8_000, 2_000)
    assert (total.bad_cents, total.open_cents) == (500, 4_000)
    assert month.categories[Category.DINING].bad_cents == 500


def test_nothing_said_means_nothing_to_regret() -> None:
    assert look_back([], NOBODY).months == []
    report = look_back([bought(0, 1_000, verdict=None)], NOBODY)
    assert (report.patterns, report.monthly_bad_cents, report.days_clear) == ([], 0, None)
    assert report.boost is None


def test_the_shop_that_comes_up_most() -> None:
    report = look_back([bought(n * 7 + 3, 3_000) for n in range(4)], NOBODY)
    top = report.patterns[0]
    assert (top.kind, top.merchant) == (PatternKind.SHOP, "CAFE")
    assert says(top) == "CAFE comes up the most: $120.00 over 4 visits."
    assert (report.regrets[0].times, report.regrets[0].cents) == (4, 12_000)
    assert report.days_clear == 0


def test_a_category_when_no_shop_stands_out() -> None:
    found = kinds(*[bought(n * 9 + 3, 3_000, f"PLACE {n}") for n in range(4)])
    assert found[0] is PatternKind.CATEGORY


def test_one_big_regret_is_named() -> None:
    report = look_back([bought(3, 50_000, "GADGETS", Category.SHOPPING), bought(12, 1_000)], NOBODY)
    assert report.patterns[0].kind is PatternKind.BIG_ONE
    assert "$500.00 at GADGETS" in says(report.patterns[0])


def test_payday_is_only_blamed_when_it_happens_after_more_than_one() -> None:
    paydays = [pay(14), pay(28), pay(42)]
    after = [bought(13, 3_000), bought(12, 3_000), bought(27, 3_000), bought(26, 3_000)]
    assert PatternKind.AFTER_PAY in kinds(*paydays, *after)
    once = [bought(13, 3_000), bought(12, 3_000), bought(13, 3_100), bought(11, 3_000)]
    assert PatternKind.AFTER_PAY not in kinds(*paydays, *once)


def test_weekends_need_to_stand_out() -> None:
    weekend = [bought(n * 7, 3_000) for n in range(5)]
    assert PatternKind.WEEKEND in kinds(*weekend)
    assert PatternKind.WEEKEND not in kinds(*[bought(n, 3_000) for n in range(14)])


def test_small_ones_add_up_and_a_better_month_is_noticed() -> None:
    long_ago = bought(80, 100, verdict=None)
    small = [bought(35 + n * 2, 1_500) for n in range(8)]
    report = look_back([long_ago, *small, bought(0, 100, verdict=None)], NOBODY)
    found = {pattern.kind: says(pattern) for pattern in report.patterns}
    assert "8 purchases of $20.00 or less came to $120.00" in found[PatternKind.SMALL]
    assert PatternKind.LESS in found
    assert report.days_clear == 35


def test_old_regrets_are_let_go() -> None:
    report = look_back([bought(200, 90_000), bought(0, 100, verdict=None)], NOBODY)
    assert (report.patterns, report.regrets, report.monthly_bad_cents) == ([], [], 0)
    assert report.days_clear == 200


def test_what_it_would_do_for_a_goal() -> None:
    goal = Goal("g", "Trip", 100_000, 0, 10_000, None)
    entries = [bought(n, 1_000) for n in range(0, 90, 3)]
    report = look_back(entries, NOBODY, [goal])
    assert report.monthly_bad_cents > 9_000
    assert report.boost and report.boost.name == "Trip"


def test_only_what_was_mostly_worth_it_is_well_spent() -> None:
    entries = [
        bought(1, 5_000, "TRAIN", Category.TRAVEL, Rating.GOOD),
        bought(1, 5_000, verdict=Rating.GOOD),
        bought(2, 6_000, verdict=None),
    ]
    assert well_spent(entries, NOBODY) == {Category.TRAVEL}
