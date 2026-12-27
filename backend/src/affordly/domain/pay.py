"""Pay from work, found among the money that comes in."""

from collections.abc import Sequence, Set

from affordly.domain.sorting_types import Row


def find_pay(rows: Sequence[Row], moves: Set[str]) -> set[str]:
    """The IDs of rows that are pay. Moves between own accounts never are."""
    return set()
