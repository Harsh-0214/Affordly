from datetime import date

import pytest

from affordly.domain.categories import Category
from affordly.domain.ledger import Entry, rejoin
from affordly.domain.periods import Month
from affordly.domain.recurring import find_recurring
from affordly.domain.splits import (
    Deposit,
    Owed,
    Part,
    SplitError,
    check_split,
    main_category,
    match_deposits,
    owed_part,
    own_part,
)
from affordly.domain.watch import double_charge
from affordly.domain.worth import shops

FOOD = own_part(3_000, Category.GROCERIES)
GIFT = own_part(2_000, Category.GIVING)
SAM = owed_part(5_000, "Sam")


def test_parts_have_to_add_up_to_money_that_went_out() -> None:
    check_split(-10_000, [FOOD, GIFT, SAM])
    check_split(-5_000, [SAM])
    assert main_category([FOOD, GIFT, SAM]) == Category.GROCERIES
    assert main_category([SAM]) == Category.TRANSFERS


@pytest.mark.parametrize(
    ("cents", "parts", "says"),
    [
        (-10_001, [FOOD, GIFT, SAM], "add up"),
        (10_000, [FOOD, GIFT, SAM], "Only money you paid"),
        (-3_000, [FOOD], "two parts"),
        (-6_000, [FOOD, Part(3_000, Category.UNCATEGORIZED)], "what each part"),
        (-6_000, [FOOD, Part(3_000, Category.PAY)], "what each part"),
    ],
)
def test_what_cannot_be_split(cents: int, parts: list[Part], says: str) -> None:
    with pytest.raises(SplitError, match=says):
        check_split(cents, parts)


def part(day: date, cents: int, category: str, split_id: str | None = "s") -> Entry:
    return Entry("card", day, "COSTCO", -cents, category, split_id)


def test_a_split_purchase_is_one_visit() -> None:
    day = date(2026, 3, 2)
    parts = [
        part(day, 2_000, Category.GIVING),
        part(day, 3_000, Category.GROCERIES),
        part(day, 5_000, Category.TRANSFERS),
    ]
    whole = part(day, 700, Category.DINING, None)
    assert rejoin([*parts, whole]) == [whole, part(day, 5_000, Category.GROCERIES)]
    assert rejoin(parts, with_owed=True) == [part(day, 10_000, Category.GROCERIES)]
    assert rejoin(parts[2:]) == []
    assert shops([*parts, whole])["COSTCO"].times == 2


def test_two_equal_parts_are_not_a_double_charge() -> None:
    day = date(2026, 3, 2)
    halves = [part(day, 5_000, Category.GROCERIES), part(day, 5_000, Category.GIVING)]
    assert double_charge(halves, Month(2026, 3)) is None


def test_a_bill_that_is_shared_is_still_the_whole_bill() -> None:
    """The bank takes all of it on the day, so what is safe to spend has to know."""
    days = [date(2026, month, 1) for month in (1, 2, 3)]
    rent = [
        Entry("bank", day, "RENT", -cents, category, str(day) if day.month > 1 else None)
        for day in days
        for cents, category in (
            [(100_000, Category.HOUSING), (100_000, Category.TRANSFERS)]
            if day.month > 1
            else [(200_000, Category.HOUSING)]
        )
    ]
    [found] = find_recurring(rent, date(2026, 3, 5))
    assert (found.latest_cents, found.charge_count) == (200_000, 3)


def owed(name: str, cents: int = 2_000, key: str = "a", shop: str = "PIZZA") -> Owed:
    return Owed(key, name, cents, date(2026, 3, 2), shop)


def paid(key: str, day: date, text: str = "E-TRANSFER", cents: int = 2_000) -> Deposit:
    return Deposit(key, day, text, text, cents)


def test_a_deposit_with_the_friends_name_is_the_best_match() -> None:
    early = paid("1", date(2026, 3, 3))
    named = paid("2", date(2026, 3, 9), "E-TRANSFER SAM LEE")
    assert match_deposits([owed("Sam")], [early, named]) == {"a": named}
    both = match_deposits([owed("Alex", key="b"), owed("Sam")], [early, named])
    assert both == {"a": named, "b": early}


def test_other_money_is_not_a_friend_paying_back() -> None:
    wrong = [
        paid("1", date(2026, 3, 1)),
        paid("2", date(2026, 7, 1)),
        paid("3", date(2026, 3, 3), cents=2_001),
        paid("4", date(2026, 3, 3), "PIZZA"),
    ]
    assert match_deposits([owed("Sam")], wrong) == {}
    assert len(match_deposits([owed("A"), owed("B", key="b")], [paid("5", date(2026, 3, 3))])) == 1
