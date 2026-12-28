from collections.abc import Sequence
from datetime import date, timedelta

from affordly.domain.categories import Category
from affordly.domain.facts import fill_in
from affordly.domain.ledger import Entry
from affordly.domain.week import Action, ActionKind, Week, WeekInput, weekly_check

LAST = date(2026, 5, 31)


def spent(
    ago: int, cents: int, category: str = Category.DINING, shop: str = "CAFE", account: str = "card"
) -> Entry:
    """Days are counted back from the newest day."""
    return Entry(account, LAST - timedelta(days=ago), shop, -cents, category)


# Fifty dollars a week, for five weeks before this one.
BEFORE = [spent(7 * week + day, 1_000) for week in range(1, 6) for day in range(5)]
STEADY = [spent(day, 1_000) for day in range(5)]


def look(entries: Sequence[Entry], **changes: object) -> Week:
    data: dict[str, object] = {
        "bill_merchants": set(),
        "limits": {},
        "friends_who_paid": 0,
        "goal": None,
        "as_of": LAST,
        **changes,
    }
    found = weekly_check(WeekInput(entries=entries, **data))  # type: ignore[arg-type]
    assert found
    return found


def says(action: Action) -> str:
    text = "".join(f"{{{s.fact}}}" if s.fact else s.text or "" for s in action.segments)
    return fill_in(text, action.facts)


def test_a_usual_week_needs_nothing() -> None:
    week = look([*BEFORE, *STEADY])
    assert (week.start, week.end) == (date(2026, 5, 25), LAST)
    assert (week.spent_cents, week.usual_cents) == (5_000, 5_000)
    assert week.days == [0, 0, 1_000, 1_000, 1_000, 1_000, 1_000]
    assert week.action.kind is ActionKind.CARRY_ON
    assert weekly_check(WeekInput([], set(), {}, 0, None, LAST)) is None


def test_bills_are_told_apart_from_everyday_spending() -> None:
    bills = [spent(1, 150_000, Category.HOUSING, "RENT"), spent(1, 1_500, shop="STREAMING")]
    week = look([*BEFORE, *STEADY, *bills], bill_merchants={"STREAMING"})
    assert (week.spent_cents, week.bills_cents) == (5_000, 151_500)
    assert week.biggest and week.biggest.merchant == "CAFE"


def test_one_wild_week_does_not_change_what_is_usual() -> None:
    week = look([*BEFORE, spent(16, 200_000, Category.TRAVEL, "FLIGHT"), *STEADY])
    assert week.usual_cents == 5_000


def test_a_category_that_jumped_gets_a_suggestion() -> None:
    week = look([*BEFORE, *STEADY, spent(2, 6_000, Category.SHOPPING, "SHOES")])
    assert week.action.kind is ActionKind.TRIM
    assert says(week.action) == (
        "shopping came to $60.00, which is $60.00 more than in a usual week."
    )
    assert week.action.category == Category.SHOPPING
    assert week.biggest and week.biggest.merchant == "SHOES"


def test_a_quiet_week_goes_to_a_goal() -> None:
    week = look([*BEFORE, spent(0, 1_000)], goal="Trip")
    assert week.action.kind is ActionKind.SAVE
    assert "$40.00 less" in says(week.action)
    assert "Trip" in says(week.action)
    assert "Trip" not in says(look([*BEFORE, spent(0, 1_000)]).action)


def test_what_makes_the_figures_right_comes_first() -> None:
    entries = [*BEFORE, *STEADY, spent(1, 500, Category.UNCATEGORIZED, "XJ9")]
    limits = {Category.DINING: 100}
    old = look(entries, limits=limits, friends_who_paid=1, as_of=LAST + timedelta(days=11))
    assert old.action.kind is ActionKind.IMPORT
    assert look(entries, limits=limits, friends_who_paid=1).action.kind is ActionKind.PAID_BACK
    sort = look(entries, limits=limits).action
    assert (sort.kind, says(sort)) == (
        ActionKind.SORT,
        "This week has 1 shop we do not know yet.",
    )
    over = look(entries[:-1], limits=limits).action
    assert (over.kind, over.category) == (ActionKind.LIMIT, Category.DINING)


def test_the_week_ends_where_every_account_in_use_does() -> None:
    """Newer chequing rows must not make the card's missing days look like saving."""
    newer = Entry("bank", LAST + timedelta(days=20), "PAYROLL", 100_000, Category.PAY)
    assert look([*BEFORE, *STEADY, newer], as_of=newer.posted_on).end == LAST
    soon = Entry("bank", LAST + timedelta(days=2), "PAYROLL", 100_000, Category.PAY)
    assert look([*BEFORE, *STEADY, soon], as_of=soon.posted_on).end == soon.posted_on


def test_the_first_weeks_have_nothing_to_compare_with() -> None:
    week = look(STEADY)
    assert week.usual_cents is None
    assert "first weeks" in says(week.action)


def test_rows_from_the_future_are_not_part_of_the_week() -> None:
    ahead = spent(-3, 9_000)
    assert look([*BEFORE, *STEADY, ahead]).spent_cents == 5_000
