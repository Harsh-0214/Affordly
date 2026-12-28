from datetime import date

import pytest

from affordly.domain.wishes import days_to_wait, ready_on


@pytest.mark.parametrize(
    ("price", "days"),
    [(1, 2), (50_00, 2), (50_01, 7), (250_00, 7), (999_99, 14), (5_000_00, 30)],
)
def test_bigger_things_take_more_nights(price: int, days: int) -> None:
    assert days_to_wait(price) == days


def test_the_day_to_decide() -> None:
    assert ready_on(50_00, date(2026, 12, 30)) == date(2027, 1, 1)
