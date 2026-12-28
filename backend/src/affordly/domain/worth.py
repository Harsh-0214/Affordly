"""Which spending gives little back, which is worth a second look, and which is fine.

These are rules of thumb about kinds of spending. The person knows better, so what they say about
a shop always wins, and money spent on needs is never called a waste.
"""

import re
from collections import defaultdict
from collections.abc import Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import date, timedelta
from decimal import Decimal
from enum import StrEnum

from affordly.domain.categories import Category
from affordly.domain.goals import Goal, months_to_cover
from affordly.domain.ledger import Entry, Rating, rejoin
from affordly.domain.money import round_cents
from affordly.domain.periods import DAYS_PER_MONTH
from affordly.domain.recurring import RecurringCharge, Rhythm, charges_a_month
from affordly.domain.spending import STALE_ACCOUNT_DAYS

WINDOW_DAYS = 90
SHORTEST_WINDOW_DAYS = 30
SMALL_PURCHASE_CENTS = 1_500
HABIT_TIMES = 4
SHOPPING_TIMES = 3
NOTICEABLE_CENTS = 1_000
DAYS_TO_JUDGE = 7


class Opinion(StrEnum):
    KEEP = "keep"
    CUT = "cut"


class LeakKind(StrEnum):
    FEES = "fees"
    BORROWING = "borrowing"
    GAMBLING = "gambling"
    DELIVERY = "delivery"
    PRICE_RISE = "price_rise"
    SUBSCRIPTION = "subscription"
    CONVENIENCE = "convenience"
    SMALL_HABIT = "small_habit"
    OFTEN = "often"


WASTE = frozenset({LeakKind.FEES, LeakKind.BORROWING, LeakKind.GAMBLING, LeakKind.DELIVERY})

_NAMES = (
    (LeakKind.BORROWING, r"MONEY MART|CASH MONEY|PAYDAY|CASH ADVANCE|EASYFINANCIAL"),
    (LeakKind.GAMBLING, r"\bOLG\b|\bBCLC\b|LOTTERY|LOTTO|CASINO|POKERSTARS|SPORTSBOOK|DRAFTKINGS"),
    (LeakKind.DELIVERY, r"UBER ?EATS|DOORDASH|SKIP ?THE ?DISHES|FANTUAN"),
    (LeakKind.CONVENIENCE, r"7-ELEVEN|CIRCLE K|COUCHE-TARD|CONVENIENCE|\bDEPANNEUR\b|\bDEP\b"),
)
_PATTERNS = tuple((kind, re.compile(pattern)) for kind, pattern in _NAMES)


@dataclass(frozen=True)
class ShopSpending:
    merchant: str
    category: str
    times: int
    times_a_month: int
    monthly_cents: int
    each_cents: int
    rhythm: Rhythm | None = None
    """Set for a bill that comes at a steady pace, whose amounts are then exact."""


@dataclass(frozen=True)
class Leak:
    kind: LeakKind
    shop: ShopSpending

    @property
    def is_waste(self) -> bool:
        return self.kind in WASTE


@dataclass(frozen=True)
class Decision:
    merchant: str
    opinion: Opinion
    decided_on: date
    before_cents: int
    """What it cost in a usual month when the person decided."""


@dataclass(frozen=True)
class Progress:
    """How a shop the person wants to cut is going, from statements newer than the decision."""

    decision: Decision
    days: int
    since_cents: int

    @property
    def saved_cents(self) -> int | None:
        """Compared with the old habit over the same days. None until there is a week to go on."""
        if self.days < DAYS_TO_JUDGE:
            return None
        usual = round_cents(Decimal(self.decision.before_cents) * self.days / DAYS_PER_MONTH)
        return usual - self.since_cents


@dataclass(frozen=True)
class GoalBoost:
    name: str
    months_sooner: int


@dataclass(frozen=True)
class Review:
    waste: list[Leak]
    maybe: list[Leak]
    cutting: list[Progress]
    kept: list[ShopSpending]
    needs: dict[str, int]
    needs_cents: int
    wants_cents: int
    boost: GoalBoost | None

    @property
    def waste_cents(self) -> int:
        return sum(leak.shop.monthly_cents for leak in self.waste)

    @property
    def maybe_cents(self) -> int:
        return sum(leak.shop.monthly_cents for leak in self.maybe)


def _steady(shop: ShopSpending, charge: RecurringCharge) -> ShopSpending:
    """An $11.95 bill is $11.95 a month, however many of them fall in the days we average over."""
    return replace(
        shop,
        times_a_month=charges_a_month(charge.rhythm),
        monthly_cents=charge.monthly_cents,
        each_cents=charge.latest_cents,
        rhythm=charge.rhythm,
    )


def shops(
    entries: Sequence[Entry], recurring: Iterable[RecurringCharge] = ()
) -> dict[str, ShopSpending]:
    """Usual monthly spending at each shop, over up to the last ninety days of each account."""
    steady = {charge.merchant: charge for charge in recurring if charge.is_active}
    refunded: set[str] = set()
    by_account: dict[str, list[Entry]] = defaultdict(list)
    entries = rejoin(entries)
    for entry in entries:
        by_account[entry.account_id].append(entry)
    newest = max((entry.posted_on for entry in entries), default=date.min)

    monthly: dict[str, Decimal] = defaultdict(Decimal)
    rate: dict[str, Decimal] = defaultdict(Decimal)
    charges: dict[str, list[Entry]] = defaultdict(list)
    for account_entries in by_account.values():
        last = max(entry.posted_on for entry in account_entries)
        if (newest - last).days > STALE_ACCOUNT_DAYS:
            continue
        first = min(entry.posted_on for entry in account_entries)
        start = max(first, last - timedelta(days=WINDOW_DAYS - 1))
        # A few days of statements say little, so they are never stretched into a whole month.
        days = max((last - start).days + 1, SHORTEST_WINDOW_DAYS)
        for entry in account_entries:
            if not entry.is_spending or entry.posted_on < start:
                continue
            monthly[entry.merchant] += entry.spent_cents * DAYS_PER_MONTH / days
            if entry.amount_cents < 0:
                rate[entry.merchant] += DAYS_PER_MONTH / days
                charges[entry.merchant].append(entry)
            elif entry.amount_cents > 0:
                refunded.add(entry.merchant)
    found_shops = {
        merchant: ShopSpending(
            merchant=merchant,
            category=max(found, key=lambda entry: entry.posted_on).category,
            times=len(found),
            times_a_month=max(round(rate[merchant]), 1),
            monthly_cents=cents,
            each_cents=sum(entry.spent_cents for entry in found) // len(found),
        )
        for merchant, found in charges.items()
        if (cents := round_cents(monthly[merchant])) > 0
    }
    return {
        merchant: _steady(shop, steady[merchant])
        if merchant in steady and merchant not in refunded
        else shop
        for merchant, shop in found_shops.items()
    }


def _leak_kind(
    shop: ShopSpending, charge: RecurringCharge | None, needs: Collection[str]
) -> LeakKind | None:
    if shop.category == Category.FEES:
        return LeakKind.FEES
    is_unsorted = shop.category == Category.UNCATEGORIZED
    if shop.category in needs and not is_unsorted:
        return None
    for kind, pattern in _PATTERNS:
        if pattern.search(shop.merchant):
            return kind
    if is_unsorted:
        return None
    if charge:
        if charge.increase_cents > 0:
            return LeakKind.PRICE_RISE
        return LeakKind.SUBSCRIPTION
    if shop.monthly_cents < NOTICEABLE_CENTS:
        return None
    if shop.each_cents <= SMALL_PURCHASE_CENTS and shop.times_a_month >= HABIT_TIMES:
        return LeakKind.SMALL_HABIT
    if shop.category == Category.SHOPPING and shop.times_a_month >= SHOPPING_TIMES:
        return LeakKind.OFTEN
    return None


def find_leaks(
    by_shop: Mapping[str, ShopSpending],
    recurring: Iterable[RecurringCharge],
    needs: Collection[str],
) -> list[Leak]:
    """Biggest first."""
    active = {charge.merchant: charge for charge in recurring if charge.is_active}
    found = [
        Leak(kind, shop)
        for shop in by_shop.values()
        if (kind := _leak_kind(shop, active.get(shop.merchant), needs))
    ]
    return sorted(found, key=lambda leak: (-leak.shop.monthly_cents, leak.shop.merchant))


def _progress(decision: Decision, entries: Sequence[Entry]) -> Progress:
    accounts = {e.account_id for e in entries if e.merchant == decision.merchant}
    last_days = [
        max(e.posted_on for e in entries if e.account_id == account) for account in accounts
    ]
    # Only count days that the statements of every account it was paid from already cover.
    through = min(last_days, default=decision.decided_on)
    since = [
        e.spent_cents
        for e in entries
        if e.merchant == decision.merchant and decision.decided_on < e.posted_on <= through
    ]
    return Progress(decision, max((through - decision.decided_on).days, 0), sum(since))


def goal_boost(goals: Iterable[Goal], extra_cents: int) -> GoalBoost | None:
    """The goal that would gain the most time from the extra money."""
    boosts = []
    for goal in goals:
        now = months_to_cover(goal.remaining_cents, goal.active_monthly_cents)
        then = months_to_cover(goal.remaining_cents, goal.active_monthly_cents + extra_cents)
        if now and then and now > then:
            boosts.append(GoalBoost(goal.name, now - then))
    return max(boosts, key=lambda boost: boost.months_sooner, default=None)


def review_spending(
    *,
    entries: Sequence[Entry],
    recurring: Iterable[RecurringCharge],
    typical: Mapping[str, int],
    needs: Collection[str],
    goals: Iterable[Goal],
    decisions: Iterable[Decision],
) -> Review:
    recurring = list(recurring)
    by_shop = shops(entries, recurring)
    decided = {decision.merchant: decision for decision in decisions}
    # What they said was worth it is not a leak, even one purchase at a time.
    not_praised = shops([e for e in entries if e.verdict != Rating.GOOD], recurring)
    leaks = [
        leak
        for leak in find_leaks(not_praised, recurring, needs)
        if leak.shop.merchant not in decided
    ]
    waste = [leak for leak in leaks if leak.is_waste]
    need_totals = {
        category: cents
        for category, cents in typical.items()
        if category in needs and category != Category.UNCATEGORIZED
    }
    needs_cents = sum(cents for category, cents in typical.items() if category in needs)
    return Review(
        waste=waste,
        maybe=[leak for leak in leaks if not leak.is_waste],
        cutting=[_progress(d, entries) for d in decided.values() if d.opinion is Opinion.CUT],
        kept=[
            by_shop[d.merchant]
            for d in decided.values()
            if d.opinion is Opinion.KEEP and d.merchant in by_shop
        ],
        needs=dict(sorted(need_totals.items(), key=lambda item: (-item[1], item[0]))),
        needs_cents=needs_cents,
        wants_cents=sum(typical.values()) - needs_cents,
        boost=goal_boost(goals, sum(leak.shop.monthly_cents for leak in waste)),
    )
