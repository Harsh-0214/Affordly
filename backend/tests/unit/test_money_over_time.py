"""Net worth, subscriptions and refunds."""

from datetime import date, timedelta

from affordly.domain.balance_history import History, Point
from affordly.domain.categories import ESSENTIAL, Category
from affordly.domain.ledger import Entry
from affordly.domain.net_worth import AccountHistory, added_up, net_worth
from affordly.domain.recurring import find_recurring
from affordly.domain.refunds import MoneyBack, Returned, is_late, match_refunds
from affordly.domain.subscriptions import subscriptions

DAY = date(2026, 5, 31)


def ago(days: int) -> date:
    return DAY - timedelta(days=days)


def account(name: str, *known: tuple[int, int], owed: bool = False) -> AccountHistory:
    points = [Point(ago(days), cents) for days, cents in known]
    return AccountHistory(name, owed, History(points, [], None))


def test_net_worth_is_owned_minus_owed_every_week() -> None:
    found = net_worth(
        [account("TFSA", (28, 1_000), (0, 5_000)), account("Visa", (28, 700), (0, 200), owed=True)],
        DAY,
    )
    assert found
    assert [point.day for point in found.points] == [ago(n) for n in (28, 21, 14, 7, 0)]
    assert [point.cents for point in found.points] == [300, 300, 300, 300, 4_800]
    assert (found.change_cents, found.lately_cents, found.assumed) == (4_500, None, [])


def test_an_account_added_later_is_not_a_windfall() -> None:
    found = net_worth([account("Old", (70, 1_000)), account("New", (0, 9_000))], DAY)
    assert found
    assert {point.cents for point in found.points} == {10_000}
    assert (found.assumed, found.lately_cents) == (["New"], 0)


def test_statements_fill_in_the_weeks_between_but_never_replace_todays_balance() -> None:
    line = [Point(ago(days), 100 * days) for days in range(30, -1, -1)]
    found = net_worth(
        [AccountHistory("Bank", False, History([Point(ago(7), 5)], [line], None))], DAY
    )
    assert found
    assert found.points[0].cents == 3_000
    assert [point.cents for point in found.points[-2:]] == [5, 5]


def test_no_line_without_two_days() -> None:
    assert net_worth([], DAY) is None
    assert net_worth([account("Bank", (0, 100))], DAY) is None
    assert net_worth([AccountHistory("Bank", False, History([], [], None))], DAY) is None


def test_a_new_account_never_looks_like_a_gain() -> None:
    points = added_up([{ago(9): 1_000, ago(2): 1_200}, {ago(2): 5_000, ago(0): 4_900}, {}])
    assert [(point.day, point.cents) for point in points] == [
        (ago(9), 6_000),
        (ago(2), 6_200),
        (ago(0), 6_100),
    ]


def charge(month: int, cents: int, shop: str, category: str) -> Entry:
    return Entry("card", date(2026, month, 4), shop, -cents, category)


def test_a_subscription_by_the_year() -> None:
    entries = [
        *[
            charge(m, 1_000 if m < 4 else 1_200, "FILMS", Category.SUBSCRIPTIONS)
            for m in range(1, 6)
        ],
        *[charge(m, 5_000, "PHONE", Category.UTILITIES) for m in range(1, 6)],
        *[charge(m, 2_000, "OLD GYM", Category.HEALTH) for m in range(1, 4)],
    ]
    found = subscriptions(entries, find_recurring(entries, date(2026, 5, 10)), ESSENTIAL)
    assert [item.charge.merchant for item in found] == ["PHONE", "FILMS", "OLD GYM"]
    phone, films, gym = found
    assert (phone.is_need, phone.yearly_cents, phone.rose_on) == (True, 60_000, None)
    assert (films.is_need, films.yearly_cents, films.paid_cents) == (False, 14_400, 5_400)
    assert (films.rose_on, films.rise_yearly_cents) == (date(2026, 4, 4), 2_400)
    assert films.since == date(2026, 1, 4)
    assert not gym.charge.is_active


def back(name: str, days: int, cents: int, shop: str = "SHOES") -> MoneyBack:
    return MoneyBack(name, ago(days), shop, shop, cents)


def test_a_refund_is_the_exact_amount_and_best_from_the_same_shop() -> None:
    returned = Returned("r", "SHOES", 5_000, ago(20))
    other, same = back("a", 10, 5_000, "SOMEONE"), back("b", 5, 5_000)
    assert match_refunds([returned], [other, same]) == {"r": same}
    assert match_refunds([returned], [other]) == {"r": other}
    assert match_refunds([returned], [back("c", 5, 4_999), back("d", 21, 5_000)]) == {}
    assert match_refunds([Returned("r", "SHOES", 5_000, ago(130))], [same]) == {}


def test_one_deposit_settles_one_return() -> None:
    pair = [Returned("r1", "SHOES", 5_000, ago(20)), Returned("r2", "SHOES", 5_000, ago(18))]
    assert match_refunds(pair, [back("a", 5, 5_000)]) == {"r1": back("a", 5, 5_000)}


def test_a_refund_is_late_after_two_weeks() -> None:
    assert not is_late(ago(13), DAY)
    assert is_late(ago(14), DAY)
