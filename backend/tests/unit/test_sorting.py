"""An answer for a shop fits money going one way, and may not fit the other."""

from collections.abc import Sequence, Set
from datetime import date

import pytest

from affordly.domain import sorting
from affordly.domain.accounts import AccountKind
from affordly.domain.categories import Category, CategorySource
from affordly.domain.categorize import merchant_key
from affordly.domain.sorting import decide
from affordly.domain.sorting_types import Row


def row(key: str, description: str, cents: int) -> Row:
    return Row(
        key,
        "everyday",
        AccountKind.CHEQUING,
        date(2026, 3, 1),
        description,
        merchant_key(description),
        cents,
    )


@pytest.mark.parametrize("answer", [Category.PAY, Category.INCOME])
def test_an_answer_for_money_in_never_covers_a_purchase(answer: Category) -> None:
    rows = [
        row("pay", "TIM HORTONS #12", 150_000),
        row("coffee", "TIM HORTONS #99", -450),
        row("unknown out", "KESTREL & CO QUEEN ST", -900),
        row("unknown in", "KESTREL & CO QUEEN ST", 90_000),
    ]
    answers = {"TIM HORTONS": str(answer), "KESTREL & CO": str(answer)}
    decided = decide(rows, set(), {}, {}, [], answers)
    assert decided["pay"] == (answer, CategorySource.USER)
    assert decided["coffee"] == (Category.DINING, CategorySource.RULE)
    # The same goes for a shop with nearly the same name.
    assert decided["unknown out"] == (Category.UNCATEGORIZED, CategorySource.NONE)
    assert decided["unknown in"] == (answer, CategorySource.USER)


def test_an_answer_for_purchases_never_covers_pay(monkeypatch: pytest.MonkeyPatch) -> None:
    def find_pay(rows: Sequence[Row], moves: Set[str], spending: Set[str]) -> set[str]:
        return {"pay"}

    monkeypatch.setattr(sorting, "find_pay", find_pay)
    rows = [
        row("pay", "TIM HORTONS #12", 150_000),
        row("coffee", "TIM HORTONS #99", -450),
        row("refund", "TIM HORTONS #99", 450),
    ]
    for answer in ("giving", "own_0123456789abcdef"):
        decided = decide(rows, set(), {"TIM HORTONS": answer}, {}, [])
        assert decided["pay"] == (Category.PAY, CategorySource.RULE)
        assert decided["coffee"] == decided["refund"] == (answer, CategorySource.USER)
    # Saying that this deposit is other money in, or a transfer, still sticks.
    for answer in (Category.INCOME, Category.TRANSFERS):
        decided = decide(rows, set(), {"TIM HORTONS": answer}, {}, [])
        assert decided["pay"] == (answer, CategorySource.USER)


def test_a_shop_can_have_an_answer_each_way() -> None:
    rows = [
        row("shift", "BOSS KAFE", 5_000),
        row("lunch", "BOSS KAFE", -500),
        row("branch shift", "BOSS KAFE QUEEN ST", 5_000),
        row("branch lunch", "BOSS KAFE QUEEN ST", -500),
        row("refund", "KESTREL & CO", 900),
    ]
    shops = {"BOSS KAFE": "dining", "KESTREL & CO": "shopping"}
    decided = decide(rows, set(), shops, {}, [], {"BOSS KAFE": "income"})
    assert {key: category for key, (category, _) in decided.items()} == {
        "shift": "income",
        "lunch": "dining",
        "branch shift": "income",
        "branch lunch": "dining",
        "refund": "shopping",
    }
