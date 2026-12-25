"""A starting budget from real spending, trimmed only as far as the person's pay requires."""

from collections.abc import Collection, Mapping
from dataclasses import dataclass

from affordly.domain.categories import ESSENTIAL
from affordly.domain.money import ceil_div

STEP_CENTS = 500


@dataclass(frozen=True)
class BudgetLine:
    category: str
    typical_cents: int
    suggested_cents: int
    target_cents: int
    is_custom: bool
    spent_cents: int

    @property
    def left_cents(self) -> int:
        return self.target_cents - self.spent_cents


@dataclass(frozen=True)
class Budget:
    lines: list[BudgetLine]
    income_cents: int | None
    saving_cents: int
    scheduled_cents: int
    is_trimmed: bool

    @property
    def total_target_cents(self) -> int:
        return sum(line.target_cents for line in self.lines)

    @property
    def total_spent_cents(self) -> int:
        return sum(line.spent_cents for line in self.lines)

    @property
    def left_over_cents(self) -> int | None:
        """Pay minus targets, planned saving and scheduled payments.

        Negative means the plan costs more than the pay.
        """
        if self.income_cents is None:
            return None
        planned = self.saving_cents + self.scheduled_cents + self.total_target_cents
        return self.income_cents - planned


def _round_up(cents: int) -> int:
    return ceil_div(cents, STEP_CENTS) * STEP_CENTS


def suggest_targets(
    typical: Mapping[str, int], available: int | None, needs: Collection[str] = ESSENTIAL
) -> dict[str, int]:
    """Start from typical spending. If that costs too much, trim the flexible categories.

    Essentials are never trimmed, and nothing is cut by more than half, because a target
    nobody can meet is not useful. Any gap that remains is reported, not hidden.
    """
    targets = {category: _round_up(cents) for category, cents in typical.items() if cents > 0}
    if available is None:
        return targets
    over = sum(targets.values()) - available
    flexible = {c: cents for c, cents in targets.items() if c not in needs}
    room = sum(flexible.values())
    if over <= 0 or not room:
        return targets
    for category, cents in flexible.items():
        after_cut = (cents - ceil_div(cents * over, room)) // STEP_CENTS * STEP_CENTS
        targets[category] = max(after_cut, _round_up(ceil_div(cents, 2)))
    return targets


def build_budget(
    *,
    typical: Mapping[str, int],
    spent: Mapping[str, int],
    custom: Mapping[str, int],
    income_cents: int | None,
    saving_cents: int,
    scheduled_cents: int = 0,
    needs: Collection[str] = ESSENTIAL,
) -> Budget:
    available = None if income_cents is None else income_cents - saving_cents - scheduled_cents
    suggested = suggest_targets(typical, available, needs)
    lines = [
        BudgetLine(
            category=category,
            typical_cents=typical.get(category, 0),
            suggested_cents=suggested.get(category, 0),
            target_cents=custom.get(category, suggested.get(category, 0)),
            is_custom=category in custom,
            spent_cents=spent.get(category, 0),
        )
        for category in suggested.keys()
        | custom.keys()
        | {c for c, cents in spent.items() if cents > 0}
    ]
    lines.sort(key=lambda line: (-line.target_cents, line.category))
    return Budget(
        lines=lines,
        income_cents=income_cents,
        saving_cents=saving_cents,
        scheduled_cents=scheduled_cents,
        is_trimmed=suggested != suggest_targets(typical, None),
    )
