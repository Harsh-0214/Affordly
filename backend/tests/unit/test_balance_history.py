from datetime import date, timedelta

import pytest

from affordly.domain.accounts import AccountKind
from affordly.domain.balance_history import (
    History,
    NoLine,
    Point,
    balance_history,
    month_flows,
    recent_progress,
)
from affordly.domain.gaps import Gap
from affordly.domain.ledger import Entry
from affordly.domain.periods import Month

CHEQUING, CARD = AccountKind.CHEQUING, AccountKind.CREDIT_CARD


def day(number: int) -> date:
    return date(2026, 3, 1) + timedelta(days=number - 1)


def cents(history: History) -> list[list[int]]:
    return [[point.cents for point in line] for line in history.lines]


# A purchase, pay, and another purchase.
MOVED = {day(1): -100, day(3): 1_000, day(4): -300}


def test_an_account_is_worked_back_from_its_balance() -> None:
    history = balance_history(CHEQUING, {day(4): 5_000}, MOVED, [])
    assert history.lines == [
        [Point(day(1), 4_300), Point(day(2), 4_300), Point(day(3), 5_300), Point(day(4), 5_000)]
    ]
    assert history.reason is None


@pytest.mark.parametrize("kind", [CARD, AccountKind.LOAN])
def test_a_purchase_adds_to_what_is_owed(kind: AccountKind) -> None:
    history = balance_history(kind, {day(4): 5_000}, MOVED, [])
    assert cents(history) == [[5_700, 5_700, 4_700, 5_000]]


def test_transactions_after_the_known_balance_roll_it_forward() -> None:
    assert cents(balance_history(CHEQUING, {day(1): 5_000}, MOVED, [])) == [
        [5_000, 5_000, 6_000, 5_700]
    ]
    # The balance at the end of the day before is where the first day starts.
    assert cents(balance_history(CHEQUING, {day(0): 5_000}, MOVED, [])) == [
        [4_900, 4_900, 5_900, 5_600]
    ]


def test_each_day_uses_the_nearest_known_balance_on_or_after_it() -> None:
    # The two do not quite agree, as when a row is missing. Both are still shown as they were given.
    history = balance_history(CHEQUING, {day(2): 4_000, day(4): 5_000}, MOVED, [])
    assert cents(history) == [[4_000, 4_000, 5_300, 5_000]]
    assert history.known == [Point(day(2), 4_000), Point(day(4), 5_000)]


def test_the_line_stops_at_a_gap() -> None:
    moved = {**MOVED, day(40): -200, day(41): -50}
    gaps = [Gap(day(5), day(39))]
    later = balance_history(CHEQUING, {day(41): 1_000}, moved, gaps)
    assert (cents(later), later.reason) == ([[1_050, 1_000]], None)
    assert later.lines[0][0].day == day(40)
    both = balance_history(CHEQUING, {day(6): 5_000, day(41): 1_000}, moved, gaps)
    assert cents(both) == [[4_300, 4_300, 5_300, 5_000], [1_050, 1_000]]
    neither = balance_history(CHEQUING, {day(20): 5_000}, moved, gaps)
    assert (neither.lines, neither.reason) == ([], NoLine.GAP)


def test_a_balance_from_before_the_transactions_is_not_joined_to_them() -> None:
    history = balance_history(CHEQUING, {day(-5): 5_000}, MOVED, [])
    assert (history.lines, history.reason) == ([], NoLine.GAP)


def test_a_balance_well_past_the_last_transaction_is_not_worked_back() -> None:
    assert cents(balance_history(CHEQUING, {day(11): 5_000}, MOVED, []))[0][-1] == 5_000
    late = balance_history(CHEQUING, {day(12): 5_000}, MOVED, [])
    assert (late.lines, late.reason) == ([], NoLine.OUT_OF_DATE)
    # An older balance still gives a line, and we still say why it stops early.
    older = balance_history(CHEQUING, {day(4): 5_000, day(30): 9_000}, MOVED, [])
    assert len(older.lines) == 1
    assert older.reason is NoLine.OUT_OF_DATE
    progress = recent_progress(older)
    assert progress is not None
    assert (progress.is_line, progress.change_cents) == (False, 4_000)


def test_an_account_that_is_always_quiet_may_have_a_later_balance() -> None:
    monthly = {date(2026, 1, 2): 100, date(2026, 2, 2): 100, date(2026, 3, 2): 100}
    end_of_month = balance_history(AccountKind.SAVINGS, {date(2026, 3, 31): 900}, monthly, [])
    assert end_of_month.reason is None
    assert end_of_month.lines[0][0].cents == 700
    much_later = balance_history(AccountKind.SAVINGS, {date(2026, 5, 1): 900}, monthly, [])
    assert much_later.reason is NoLine.OUT_OF_DATE


def test_no_transactions_or_no_balance_gives_no_line() -> None:
    known = {day(9): 200, day(1): 100}
    dots = balance_history(CHEQUING, known, {}, [])
    assert dots == History([Point(day(1), 100), Point(day(9), 200)], [], NoLine.NO_HISTORY)
    assert balance_history(CHEQUING, {}, MOVED, []) == History([], [], NoLine.NO_BALANCE)
    one_day = balance_history(CHEQUING, {day(1): 100}, {day(1): -5}, [])
    assert (one_day.lines, one_day.reason) == ([], NoLine.NO_HISTORY)


def test_investments_never_get_a_line() -> None:
    history = balance_history(AccountKind.TFSA, {day(1): 100, day(4): 500}, MOVED, [])
    assert (history.lines, history.reason) == ([], NoLine.NO_HISTORY)
    progress = recent_progress(history)
    assert progress is not None
    assert (progress.is_line, progress.change_cents) == (False, 400)


def test_progress_covers_the_last_month_and_needs_two_points() -> None:
    moved = {day(n): 10 for n in range(1, 91)}
    progress = recent_progress(balance_history(CHEQUING, {day(90): 1_000}, moved, []))
    assert progress is not None
    assert len(progress.points) == 30
    assert progress.change_cents == 290
    assert recent_progress(balance_history(CHEQUING, {day(1): 100}, {}, [])) is None
    assert recent_progress(balance_history(CHEQUING, {}, moved, [])) is None


def test_months_add_up_both_ways_and_leave_out_the_missing_ones() -> None:
    entries = [
        Entry("a", posted_on, "x", amount, "other")
        for posted_on, amount in (
            (date(2026, 1, 5), -100),
            (date(2026, 1, 6), 700),
            (date(2026, 1, 7), -50),
            (date(2026, 5, 2), -20),
        )
    ]
    gap = Gap(date(2026, 1, 8), date(2026, 3, 31))
    assert [(str(m.month), m.in_cents, m.out_cents) for m in month_flows(entries, [gap])] == [
        ("2026-05", 0, 20),
        ("2026-04", 0, 0),
        ("2026-01", 700, 150),
    ]
    assert month_flows([], []) == []
    assert month_flows(entries[:1], [])[0].month == Month(2026, 1)


def test_one_quiet_spell_does_not_excuse_a_late_balance() -> None:
    first = date(2026, 1, 1)
    days = [first + timedelta(days=n) for n in range(90)]
    moved = {d: -5_000 for d in days if not date(2026, 2, 5) <= d <= date(2026, 2, 23)}
    late = balance_history(CHEQUING, {date(2026, 4, 19): 100_000}, moved, [])
    assert (late.lines, late.reason) == ([], NoLine.OUT_OF_DATE)


def test_progress_never_comes_from_before_a_gap() -> None:
    moved = {**MOVED, day(40): -200, day(41): -50}
    gaps = [Gap(day(5), day(39))]
    history = balance_history(CHEQUING, {day(4): 5_000}, moved, gaps)
    assert (len(history.lines), history.is_current) == (1, False)
    assert recent_progress(history) is None
    two = balance_history(CHEQUING, {day(1): 4_300, day(4): 5_000}, moved, gaps)
    progress = recent_progress(two)
    assert progress is not None
    assert (progress.is_line, progress.change_cents) == (False, 700)
