"""Money that only moved between a person's own accounts.

A debit in one account and an equal credit in another a few days apart are two halves of one
move, as long as the wording of at least one half says so and the other half does not disagree.
"""

from collections import defaultdict
from collections.abc import Iterable, Mapping, Sequence
from datetime import date, timedelta
from enum import IntEnum

from affordly.domain.accounts import OWED, AccountKind
from affordly.domain.bank_words import (
    cannot_be_a_move,
    is_move_wording,
    is_person_to_person,
    says_nothing,
)
from affordly.domain.categorize import known_shop, pays_own_card
from affordly.domain.sorting_types import Row

MAX_DAYS_APART = 5
MAX_DAYS_APART_E_TRANSFER = 1
MAX_ROUNDS = 4
"""How often to look again after dropping pairs that were in doubt."""


class _Says(IntEnum):
    """What the wording of one half says. Higher is stronger."""

    NOTHING = 0
    MOVE = 1
    CARD_PAYMENT = 2


_BEST_FIRST = sorted(
    ((out, into) for out in _Says for into in _Says if out or into),
    key=lambda pair: (-sum(pair), pair),
)
_NEAREST_FIRST = sorted(range(-MAX_DAYS_APART, MAX_DAYS_APART + 1), key=lambda d: (abs(d), -d))


def _says(row: Row) -> _Says | None:
    """None when this row cannot be half of a move. When in doubt it is not, so money shows."""
    if pays_own_card(row.description, row.amount_cents, row.kind):
        return None if cannot_be_a_move(row.description) else _Says.CARD_PAYMENT
    if cannot_be_a_move(row.description) or is_person_to_person(row.description):
        return None
    on_card = row.kind is AccountKind.CREDIT_CARD
    if is_move_wording(row.description, row.amount_cents, on_card=on_card):
        return _Says.MOVE
    # On a card, money out is a purchase and money in is a refund, unless the wording differs.
    if (
        row.kind in OWED
        or known_shop(row.description)
        or not says_nothing(row.description, row.amount_cents)
    ):
        return None
    return _Says.NOTHING


def _order(row: Row) -> tuple[date, str, str, str, str]:
    """Settles ties the same way whatever order rows arrive in. IDs come last, as chance."""
    return row.posted_on, row.kind, row.description, row.account_id, row.id


def _fits(out: Row, out_says: _Says, into: Row) -> bool:
    return out.account_id != into.account_id and (
        out_says is not _Says.CARD_PAYMENT or into.kind in OWED
    )


def _pair_worded(
    debits: Sequence[Row], credits: Sequence[Row], wording: Mapping[str, _Says | None]
) -> Iterable[tuple[Row, Row]]:
    """Best wording first, then the nearest day. Each row is used once."""
    waiting = [
        (row, says) for row in sorted(debits, key=_order) if (says := wording[row.id]) is not None
    ]
    # Credits by day and wording, then by account, so nobody's history needs every pair compared.
    free: dict[tuple[date, _Says], dict[str, list[Row]]] = defaultdict(dict)
    for row in sorted(credits, key=_order, reverse=True):
        if (says := wording[row.id]) is not None:
            free[row.posted_on, says].setdefault(row.account_id, []).append(row)
    for out_wants, into_wants in _BEST_FIRST:
        for days in _NEAREST_FIRST:
            still = []
            for row, says in waiting:
                piles = free.get((row.posted_on + timedelta(days=days), into_wants), {})
                options = [p for p in piles.values() if p and _fits(row, says, p[-1])]
                if says is not out_wants or not options:
                    still.append((row, says))
                    continue
                yield row, min(options, key=lambda pile: _order(pile[-1])).pop()
            waiting = still


def _pair_e_transfers(debits: Sequence[Row], credits: Sequence[Row]) -> Iterable[tuple[Row, Row]]:
    """An e-transfer usually goes to someone else, so both halves must have only one match."""

    def near(row: Row, others: dict[date, list[Row]]) -> list[Row]:
        reach = range(-MAX_DAYS_APART_E_TRANSFER, MAX_DAYS_APART_E_TRANSFER + 1)
        found: list[Row] = []
        for days in reach:
            for other in others.get(row.posted_on + timedelta(days=days), ()):
                if other.account_id != row.account_id:
                    found.append(other)
                    if len(found) > 1:
                        return found
        return found

    def by_day(rows: Sequence[Row]) -> dict[date, list[Row]]:
        days: dict[date, list[Row]] = defaultdict(list)
        for row in rows:
            if is_person_to_person(row.description) and not cannot_be_a_move(row.description):
                days[row.posted_on].append(row)
        return days

    out_days, in_days = by_day(debits), by_day(credits)
    for rows in out_days.values():
        for row in rows:
            if len(match := near(row, in_days)) == 1 and len(near(match[0], out_days)) == 1:
                yield row, match[0]


def pair_moves(rows: Iterable[Row]) -> dict[str, str]:
    """The ID of the other half, for every row that is half of a move."""
    by_amount: dict[int, tuple[list[Row], list[Row]]] = defaultdict(lambda: ([], []))
    payees: dict[str, list[str]] = defaultdict(list)
    for row in rows:
        if row.amount_cents:
            by_amount[abs(row.amount_cents)][row.amount_cents > 0].append(row)
        if row.amount_cents < 0:
            payees[row.merchant].append(row.id)
    both_ways = [found for found in by_amount.values() if all(found)]
    # Most rows repeat an earlier one, and reading the words takes the most time here.
    seen: dict[tuple[str, bool, AccountKind], _Says | None] = {}
    wording: dict[str, _Says | None] = {}
    for row in (row for found in both_ways for side in found for row in side):
        looks = row.description, row.amount_cents > 0, row.kind
        if looks not in seen:
            seen[looks] = _says(row)
        wording[row.id] = seen[looks]
    unworded = {
        row.id: row.merchant
        for debits, _ in both_ways
        for row in debits
        if wording[row.id] is _Says.NOTHING
    }

    partner: dict[str, str] = {}
    for _ in range(MAX_ROUNDS):
        partner = {}
        for debits, credits in both_ways:
            pairs = (*_pair_worded(debits, credits, wording), *_pair_e_transfers(debits, credits))
            for out, into in pairs:
                partner[out.id], partner[into.id] = into.id, out.id
        # A payee that is also paid without any match is probably a bill, not the person's account.
        unmatched = {
            merchant for merchant, keys in payees.items() if any(k not in partner for k in keys)
        }
        doubtful = [
            key for key, merchant in unworded.items() if key in partner and merchant in unmatched
        ]
        if not doubtful:
            break
        for key in doubtful:
            # The other half is free again, and may now find its real match.
            del partner[partner.pop(key)]
            wording[key] = None
    return partner


def find_moves(rows: Iterable[Row]) -> set[str]:
    """The IDs of rows that are one half of a move between two of the person's accounts."""
    return set(pair_moves(rows))
