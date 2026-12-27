"""Small savings challenges: chosen from how someone spends, and judged by their statements."""

from collections import Counter
from collections.abc import Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from enum import StrEnum

from affordly.domain.categories import Category
from affordly.domain.ledger import Entry

FLEXIBLE = frozenset(
    {
        Category.DINING,
        Category.SHOPPING,
        Category.ENTERTAINMENT,
        Category.PERSONAL,
        Category.TRAVEL,
    }
)
"""What someone can do without for a few days. A person's own wants count as well."""
CAN_TRIM = FLEXIBLE | {Category.GROCERIES, Category.TRANSPORT}
WEEK = 7
MONTH = 30
TRIM_TO_PERCENT = 80
ROUND_TO = 500
WORTH_TRIMMING_CENTS = 5_000
OFTEN = 4
LOOK_BACK_DAYS = 28
ACCOUNT_IN_USE_DAYS = 60
WAIT_FOR_STATEMENTS_DAYS = 45


class ChallengeKind(StrEnum):
    TRIM = "trim"
    """Stay under an amount on one category for a month."""
    SKIP = "skip"
    """Nothing at all on one category for a week."""
    QUIET = "quiet"
    """A number of days without treats in one week."""


class ChallengeStatus(StrEnum):
    RUNNING = "running"
    WAITING = "waiting"
    """The days are over, and the statements that show how it went are still to come."""
    WON = "won"
    MISSED = "missed"


@dataclass(frozen=True)
class Offer:
    kind: ChallengeKind
    category: str | None
    days: int
    target_cents: int
    target_days: int
    usual_cents: int
    """What the same number of days normally costs."""


@dataclass(frozen=True)
class Challenge:
    kind: ChallengeKind
    category: str | None
    starts_on: date
    ends_on: date
    target_cents: int
    target_days: int
    usual_cents: int


@dataclass(frozen=True)
class Progress:
    status: ChallengeStatus
    spent_cents: int
    quiet_days: int
    known_through: date | None
    saved_cents: int
    """Only once it is won: what was not spent, against the usual."""


def find_offers(
    entries: Sequence[Entry],
    typical: Mapping[str, int],
    own_wants: Collection[str],
    crept_up: str | None,
    as_of: date,
) -> list[Offer]:
    """One of each kind at most. `typical` is a usual month and `as_of` the newest statement."""
    flexible = FLEXIBLE | set(own_wants)
    offers = []
    big = {
        name: cents
        for name, cents in typical.items()
        if name in CAN_TRIM | flexible and cents >= WORTH_TRIMMING_CENTS
    }
    trim = crept_up if crept_up in big else max(big, key=lambda name: (big[name], name), default="")
    if trim:
        target = big[trim] * TRIM_TO_PERCENT // 100 // ROUND_TO * ROUND_TO
        offers.append(Offer(ChallengeKind.TRIM, trim, MONTH, target, 0, big[trim]))
    since = as_of - timedelta(days=LOOK_BACK_DAYS - 1)
    recent = [
        entry
        for entry in entries
        if since <= entry.posted_on <= as_of
        and entry.category in flexible
        and entry.spent_cents > 0
    ]
    counts = Counter(entry.category for entry in recent)
    often = [
        (count, name) for name, count in counts.items() if count >= OFTEN and typical.get(name)
    ]
    if often:
        # Something other than the first challenge if there is a choice.
        _, skip = max(often, key=lambda pair: (pair[1] != trim, *pair))
        offers.append(Offer(ChallengeKind.SKIP, skip, WEEK, 0, 0, typical[skip] * WEEK // MONTH))
    treats = sum(cents for name, cents in typical.items() if name in flexible and cents > 0)
    if recent and treats:
        usual_quiet = (LOOK_BACK_DAYS - len({entry.posted_on for entry in recent})) // 4
        goal = min(max(usual_quiet + 1, 3), WEEK - 1)
        offers.append(Offer(ChallengeKind.QUIET, None, WEEK, 0, goal, treats * WEEK // MONTH))
    return offers


def check(
    challenge: Challenge, entries: Sequence[Entry], own_wants: Collection[str], today: date
) -> Progress:
    counted = {challenge.category} if challenge.category else FLEXIBLE | set(own_wants)
    known = _known_through(challenge, entries, counted, today)
    here = [
        entry
        for entry in entries
        if entry.category in counted and challenge.starts_on <= entry.posted_on <= challenge.ends_on
    ]
    spent = sum(entry.spent_cents for entry in here)
    last = min(known, challenge.ends_on) if known else None
    days_seen = max((last - challenge.starts_on).days + 1, 0) if last else 0
    busy = {
        entry.posted_on
        for entry in here
        if entry.spent_cents > 0 and last and entry.posted_on <= last
    }
    quiet = days_seen - len(busy)
    days = (challenge.ends_on - challenge.starts_on).days + 1
    if challenge.kind is ChallengeKind.QUIET:
        won = quiet >= challenge.target_days
        missed = quiet + days - days_seen < challenge.target_days
    else:
        missed = spent > challenge.target_cents
        won = not missed and days_seen == days
    if won or missed:
        status = ChallengeStatus.WON if won else ChallengeStatus.MISSED
    elif today > challenge.ends_on:
        status = ChallengeStatus.WAITING
    else:
        status = ChallengeStatus.RUNNING
    saved = max(challenge.usual_cents - max(spent, 0), 0) if won and days_seen == days else 0
    return Progress(status, spent, quiet, known, saved)


def _known_through(
    challenge: Challenge, entries: Iterable[Entry], counted: Collection[str], today: date
) -> date | None:
    """The day up to which every account used for these purchases has rows.

    One new chequing statement says nothing about what went on the card.
    """
    since = challenge.starts_on - timedelta(days=ACCOUNT_IN_USE_DAYS)
    newest: dict[str, date] = {}
    used = set()
    for entry in entries:
        account = entry.account_id
        newest[account] = max(newest.get(account, entry.posted_on), entry.posted_on)
        if entry.category in counted and entry.posted_on >= since:
            used.add(account)
    if not newest:
        return None
    if today > challenge.ends_on + timedelta(days=WAIT_FOR_STATEMENTS_DAYS):
        # An account that is no longer imported should not keep this open forever.
        used = set()
    known = [newest[account] for account in used] or [max(newest.values())]
    return min(known)
