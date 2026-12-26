from datetime import date, timedelta

from affordly.domain.gaps import Gap, find_gaps

START = date(2026, 1, 1)


def every(step: int, start: int, stop: int) -> list[date]:
    return [START + timedelta(days=n) for n in range(start, stop, step)]


def test_a_missing_month_in_a_busy_account_is_found() -> None:
    days = every(1, 0, 60) + every(1, 90, 150)
    assert find_gaps(days) == [Gap(START + timedelta(days=60), START + timedelta(days=89))]


def test_quiet_accounts_and_short_breaks_are_left_alone() -> None:
    assert find_gaps([]) == []
    assert find_gaps(every(30, 0, 360)) == []
    assert find_gaps(every(1, 0, 60) + every(1, 75, 150)) == []


def test_the_order_of_the_days_does_not_matter() -> None:
    days = every(1, 0, 60) + every(1, 90, 150)
    assert find_gaps(reversed(days)) == find_gaps(days)
