from hypothesis import given
from hypothesis import strategies as st

from affordly.domain.budget import STEP_CENTS, build_budget, suggest_targets
from affordly.domain.categories import ESSENTIAL, NOT_SPENDING, Category

RENT, FOOD, FUN = Category.HOUSING, Category.DINING, Category.ENTERTAINMENT
spending = st.dictionaries(
    st.sampled_from([c for c in Category if c not in NOT_SPENDING]), st.integers(0, 1_000_000)
)


def test_suggestions_round_typical_spending_up_to_five_dollars() -> None:
    assert suggest_targets({RENT: 152_000, FOOD: 21_301}, None) == {RENT: 152_000, FOOD: 21_500}


def test_nothing_is_trimmed_when_pay_covers_it() -> None:
    assert suggest_targets({RENT: 100_000, FOOD: 20_000}, 120_000) == {RENT: 100_000, FOOD: 20_000}


def test_only_flexible_categories_are_trimmed_in_proportion() -> None:
    targets = suggest_targets({RENT: 100_000, FOOD: 40_000, FUN: 20_000}, 145_000)
    assert targets == {RENT: 100_000, FOOD: 30_000, FUN: 15_000}


def test_cuts_stop_at_half_and_the_gap_is_reported() -> None:
    budget = build_budget(
        typical={RENT: 100_000, FOOD: 40_000}, spent={}, custom={}, income_cents=90_000,
        saving_cents=0,
    )  # fmt: skip
    assert [line.target_cents for line in budget.lines] == [100_000, 20_000]
    assert budget.is_trimmed
    assert budget.left_over_cents == -30_000


def test_custom_targets_win_and_planned_saving_counts() -> None:
    budget = build_budget(
        typical={RENT: 100_000, FOOD: 20_000},
        spent={FOOD: 25_000, FUN: 1_000},
        custom={FOOD: 22_000},
        income_cents=200_000,
        saving_cents=30_000,
    )
    food = next(line for line in budget.lines if line.category is FOOD)
    assert (food.target_cents, food.suggested_cents, food.is_custom) == (22_000, 20_000, True)
    assert food.left_cents == -3_000
    assert budget.total_target_cents == 122_000
    assert budget.total_spent_cents == 26_000
    assert budget.left_over_cents == 48_000
    assert not budget.is_trimmed


def test_a_custom_target_of_zero_is_respected() -> None:
    budget = build_budget(
        typical={FOOD: 20_000}, spent={}, custom={FOOD: 0}, income_cents=None, saving_cents=0
    )
    assert budget.lines[0].target_cents == 0
    assert budget.left_over_cents is None


@given(spending, st.integers(-500_000, 3_000_000))
def test_suggestions_are_never_harsher_than_promised(
    typical: dict[Category, int], available: int
) -> None:
    before = suggest_targets(typical, None)
    after = suggest_targets(typical, available)
    assert before.keys() == after.keys()
    for category, cents in after.items():
        assert cents % STEP_CENTS == 0
        assert before[category] <= cents * 2
        assert cents <= before[category]
        if category in ESSENTIAL:
            assert cents == before[category]
