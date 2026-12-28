"""Everything owned minus everything owed, week by week.

Between two balances we follow the statements where we can. Before the first thing we know about
an account, we say that it held steady, and name it, because leaving it out would look like the
person suddenly got richer the day they added it.
"""

from bisect import bisect_right
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date, timedelta

from affordly.domain.balance_history import History, Point

MOST_WEEKS = 104
WEEK = timedelta(days=7)
LATELY = timedelta(days=30)


@dataclass(frozen=True)
class AccountHistory:
    name: str
    is_owed: bool
    history: History


@dataclass(frozen=True)
class Worth:
    day: date
    owned_cents: int
    owed_cents: int

    @property
    def cents(self) -> int:
        return self.owned_cents - self.owed_cents


@dataclass(frozen=True)
class NetWorth:
    points: list[Worth]
    assumed: list[str]
    """Accounts we only know about from later on, taken to have held steady before that."""

    @property
    def change_cents(self) -> int:
        return self.points[-1].cents - self.points[0].cents

    @property
    def lately_cents(self) -> int | None:
        """How much it moved in about the last month. None if the line is shorter than that."""
        last = self.points[-1]
        before = [point for point in self.points if point.day <= last.day - LATELY]
        return last.cents - before[-1].cents if before else None


class _Track:
    """What one account held on any day."""

    def __init__(self, history: History) -> None:
        # Past the newest balance we were given, that balance stands: it is what every other page
        # shows, and the person can see how old it is.
        newest = history.known[-1]
        found = {
            point.day: point.cents
            for line in history.lines
            for point in line
            if point.day < newest.day
        }
        found.update({point.day: point.cents for point in history.known})
        self.days = sorted(found)
        self.cents = [found[day] for day in self.days]

    def on(self, day: date) -> int:
        place = bisect_right(self.days, day)
        return self.cents[max(place - 1, 0)]


def net_worth(accounts: Sequence[AccountHistory], as_of: date) -> NetWorth | None:
    """None until there are two days to draw a line between."""
    known = [account for account in accounts if account.history.known]
    if not known:
        return None
    tracks = [(account, _Track(account.history)) for account in known]
    first = max(min(track.days[0] for _, track in tracks), as_of - MOST_WEEKS * WEEK)
    if first >= as_of:
        return None
    days = [as_of]
    while days[-1] - WEEK > first:
        days.append(days[-1] - WEEK)
    days.append(first)
    return NetWorth(
        points=[
            Worth(
                day=day,
                owned_cents=sum(track.on(day) for account, track in tracks if not account.is_owed),
                owed_cents=sum(track.on(day) for account, track in tracks if account.is_owed),
            )
            for day in reversed(days)
        ],
        assumed=[account.name for account, track in tracks if track.days[0] > first],
    )


def added_up(accounts: Sequence[Mapping[date, int]]) -> list[Point]:
    """Several accounts as one, on each day that any of them has something new.

    An account that came later counts from the start, so adding one never looks like a gain.
    """
    tracks = [
        _Track(History([Point(day, known[day]) for day in sorted(known)], [], None))
        for known in accounts
        if known
    ]
    days = sorted({day for track in tracks for day in track.days})
    return [Point(day, sum(track.on(day) for track in tracks)) for day in days]
