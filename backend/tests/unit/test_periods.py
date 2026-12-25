from datetime import UTC, date, datetime

import pytest

from affordly.domain.periods import (
    Month,
    PayFrequency,
    add_months,
    monthly_pay,
    next_pay_on_or_after,
    today_in,
    whole_months_between,
)


def test_today_depends_on_the_time_zone() -> None:
    now = datetime(2026, 3, 1, 4, 30, tzinfo=UTC)
    assert today_in("America/Toronto", now) == date(2026, 2, 28)
    assert today_in("America/St_Johns", now) == date(2026, 3, 1)
    with pytest.raises(ValueError):
        today_in("America/Toronto", datetime(2026, 3, 1))  # noqa: DTZ001


def test_add_months_keeps_to_real_dates() -> None:
    assert add_months(date(2027, 1, 31), 1) == date(2027, 2, 28)
    assert add_months(date(2028, 1, 31), 1) == date(2028, 2, 29)
    assert add_months(date(2026, 12, 15), 1) == date(2027, 1, 15)


def test_whole_months_between() -> None:
    assert whole_months_between(date(2026, 1, 15), date(2026, 3, 14)) == 1
    assert whole_months_between(date(2026, 1, 15), date(2026, 3, 15)) == 2
    assert whole_months_between(date(2026, 1, 31), date(2026, 2, 28)) == 1
    assert whole_months_between(date(2026, 3, 1), date(2026, 1, 1)) == 0


@pytest.mark.parametrize(
    ("frequency", "expected"),
    [
        (PayFrequency.WEEKLY, 433333),
        (PayFrequency.BIWEEKLY, 216667),
        (PayFrequency.SEMIMONTHLY, 200000),
        (PayFrequency.MONTHLY, 100000),
    ],
)
def test_monthly_pay_uses_the_number_of_pays_in_a_year(
    frequency: PayFrequency, expected: int
) -> None:
    assert monthly_pay(100_000, frequency) == expected


@pytest.mark.parametrize(
    ("known", "frequency", "today", "expected"),
    [
        (date(2026, 3, 6), PayFrequency.BIWEEKLY, date(2026, 3, 7), date(2026, 3, 20)),
        (date(2026, 3, 6), PayFrequency.BIWEEKLY, date(2026, 3, 6), date(2026, 3, 6)),
        (date(2026, 6, 5), PayFrequency.WEEKLY, date(2026, 3, 4), date(2026, 3, 6)),
        (date(2026, 1, 31), PayFrequency.MONTHLY, date(2026, 2, 3), date(2026, 2, 28)),
        (date(2026, 1, 15), PayFrequency.SEMIMONTHLY, date(2026, 1, 16), date(2026, 1, 30)),
        (date(2026, 1, 30), PayFrequency.SEMIMONTHLY, date(2026, 2, 1), date(2026, 2, 15)),
    ],
)
def test_next_payday(known: date, frequency: PayFrequency, today: date, expected: date) -> None:
    assert next_pay_on_or_after(known, frequency, today) == expected


def test_month_parsing_refuses_nonsense() -> None:
    assert Month.parse("2026-02").last == date(2026, 2, 28)
    for text in ("2026-13", "2026", "", "abcd-ef"):
        with pytest.raises(ValueError):
            Month.parse(text)
