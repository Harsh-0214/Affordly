"""Decides the category of every row, always from scratch.

The order files arrive in cannot matter, a deleted rule leaves nothing behind, and better rules
repair old rows by themselves. A row set by hand is never decided here.
"""

from collections.abc import Mapping, Sequence, Set

from affordly.domain.accounts import OWED
from affordly.domain.categories import Category, CategorySource
from affordly.domain.categorize import categorize
from affordly.domain.pay import find_pay
from affordly.domain.sorting_types import Row
from affordly.domain.text_rules import TextRule, match_text
from affordly.domain.transfers import find_moves

SORTER_VERSION = 1
"""Raise this when the same rows would now sort differently. Everyone is then sorted again."""

type Decision = tuple[str, CategorySource]


def decide(
    rows: Sequence[Row],
    hand_ids: Set[str],
    shops: Mapping[str, str],
    ai_shops: Mapping[str, str],
    texts: Sequence[TextRule],
) -> dict[str, Decision]:
    """What the person said comes before anything we worked out ourselves."""
    moves = find_moves(rows)
    pay = find_pay(rows, moves)
    remembered = {shop: (category, CategorySource.USER) for shop, category in shops.items()}

    by_words: dict[tuple[str, int, bool], Decision] = {}

    def pick(row: Row) -> Decision:
        if category := match_text(row.description, texts):
            return category, CategorySource.TEXT
        if row.merchant in remembered:
            return remembered[row.merchant]
        if row.id in moves:
            return Category.TRANSFERS, CategorySource.MOVE
        if row.id in pay:
            return Category.PAY, CategorySource.RULE
        # The words only depend on these three, and most rows repeat an earlier one.
        sign = (row.amount_cents > 0) - (row.amount_cents < 0)
        looks = row.description, sign, row.kind in OWED
        if looks not in by_words:
            by_words[looks] = categorize(
                row.description,
                row.amount_cents,
                remembered,
                ai_shops=ai_shops,
                is_card=row.kind in OWED,
            )
        return by_words[looks]

    return {row.id: pick(row) for row in rows if row.id not in hand_ids}
