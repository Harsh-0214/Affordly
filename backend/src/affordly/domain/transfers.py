"""Money that only moved between a person's own accounts."""

from collections.abc import Sequence

from affordly.domain.sorting_types import Row


def find_moves(rows: Sequence[Row]) -> set[str]:
    """The IDs of rows that are one half of a move between two of the person's accounts."""
    return set()
