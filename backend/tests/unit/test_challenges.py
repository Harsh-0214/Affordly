from datetime import date, timedelta

import pytest

from affordly.domain.categories import Category
from affordly.domain.challenges import (
    Challenge,
    ChallengeKind,
    ChallengeStatus,
    Progress,
    check,
    find_offers,
)
from affordly.domain.ledger import Entry

START = date(2026, 5, 4)


def spent(day: int, cents: int, category: str = Category.DINING, account: str = "card") -> Entry:
    """Days count from the start of the challenge. Below zero is before it."""
    return Entry(account, START + timedelta(days=day), "SHOP", -cents, category)


def taken(kind: ChallengeKind, category: str | None, days: int = 7) -> Challenge:
    end = START + timedelta(days=days - 1)
    return Challenge(kind, category, START, end, 10_000 if days == 30 else 0, 3, 5_000)


def look(challenge: Challenge, entries: list[Entry], day: int) -> Progress:
    return check(challenge, entries, (), START + timedelta(days=day))


SKIP = taken(ChallengeKind.SKIP, Category.DINING)
TRIM = taken(ChallengeKind.TRIM, Category.DINING, 30)
QUIET = taken(ChallengeKind.QUIET, None)


def test_a_week_without_is_won_once_the_statements_show_it() -> None:
    before = [spent(-3, 900)]
    assert look(SKIP, before, 3).status is ChallengeStatus.RUNNING
    assert look(SKIP, before, 8).status is ChallengeStatus.WAITING
    done = look(SKIP, [*before, spent(8, 900)], 8)
    assert (done.status, done.saved_cents) == (ChallengeStatus.WON, 5_000)


def test_one_purchase_ends_a_week_without() -> None:
    slipped = look(SKIP, [spent(2, 400)], 3)
    assert (slipped.status, slipped.spent_cents) == (ChallengeStatus.MISSED, 400)
    assert slipped.saved_cents == 0


def test_another_account_does_not_prove_it() -> None:
    rows = [spent(-3, 900), spent(9, 100, Category.UTILITIES, "chequing")]
    assert look(SKIP, rows, 10).status is ChallengeStatus.WAITING
    # After a while we stop waiting for an account that is no longer imported.
    assert look(SKIP, rows, 60).status is ChallengeStatus.WON


def test_staying_under_an_amount() -> None:
    rows = [spent(1, 4_000), spent(20, 3_000)]
    going = look(TRIM, rows, 21)
    assert (going.status, going.spent_cents) == (ChallengeStatus.RUNNING, 7_000)
    assert look(TRIM, [*rows, spent(21, 3_001)], 22).status is ChallengeStatus.MISSED
    assert look(TRIM, [*rows, spent(35, 9_000)], 36).status is ChallengeStatus.WON
    # It cost more than usual, so nothing was saved.
    assert look(TRIM, [*rows, spent(35, 9_000)], 36).saved_cents == 0


def test_quiet_days_count_treats_and_not_bills() -> None:
    rows = [spent(0, 500), spent(1, 90_000, Category.HOUSING), spent(2, 900, Category.GROCERIES)]
    going = look(QUIET, rows, 3)
    # The rent and the groceries leave those two days quiet.
    assert (going.status, going.quiet_days) == (ChallengeStatus.RUNNING, 2)
    assert look(QUIET, [*rows, spent(3, 100)], 3).quiet_days == 2
    won = look(QUIET, [*rows, spent(5, 100)], 6)
    assert (won.status, won.quiet_days, won.saved_cents) == (ChallengeStatus.WON, 4, 0)
    whole = look(QUIET, [*rows, spent(9, 100)], 9)
    assert whole.saved_cents == 4_500


def test_too_many_treats_misses_the_quiet_days() -> None:
    rows = [spent(day, 100) for day in range(5)]
    assert look(QUIET, rows, 5).status is ChallengeStatus.MISSED


def test_a_persons_own_wants_count() -> None:
    rows = [spent(day, 100, "own_1") for day in range(5)]
    day = START + timedelta(days=5)
    assert check(QUIET, rows, ("own_1",), day).status is ChallengeStatus.MISSED
    assert check(QUIET, rows, (), day).status is not ChallengeStatus.MISSED


def test_offers_come_from_real_spending() -> None:
    rows = [spent(-day, 1_000) for day in range(1, 12, 2)]
    rows += [spent(-day, 2_000, Category.SHOPPING) for day in range(1, 9, 2)]
    typical: dict[str, int] = {
        Category.DINING: 32_300,
        Category.SHOPPING: 15_000,
        Category.HOUSING: 150_000,
    }
    trim, skip, quiet = find_offers(rows, typical, (), Category.DINING, START)
    assert (trim.kind, trim.category, trim.target_cents) == (ChallengeKind.TRIM, "dining", 25_500)
    assert (skip.category, skip.days, skip.usual_cents) == ("shopping", 7, 3_500)
    assert (quiet.category, quiet.target_days, quiet.usual_cents) == (None, 6, 11_036)


@pytest.mark.parametrize("crept", [Category.HOUSING, None])
def test_rent_is_never_a_challenge(crept: str | None) -> None:
    offers = find_offers(
        [], {Category.HOUSING: 90_000, Category.GROCERIES: 9_000}, (), crept, START
    )
    assert [offer.category for offer in offers] == ["groceries"]
    assert find_offers([], {}, (), crept, START) == []
