"""Savings goals: how far along, how much a month it takes, and when it will be done."""

from dataclasses import dataclass
from datetime import date
from enum import StrEnum

from affordly.domain.money import ceil_div
from affordly.domain.periods import add_months, whole_months_between

MAX_MONTHS = 600


class GoalStatus(StrEnum):
    DONE = "done"
    ON_TRACK = "on_track"
    BEHIND = "behind"
    OVERDUE = "overdue"
    NO_PLAN = "no_plan"


@dataclass(frozen=True)
class Goal:
    id: str
    name: str
    target_cents: int
    saved_cents: int
    monthly_cents: int
    deadline: date | None

    @property
    def remaining_cents(self) -> int:
        return max(self.target_cents - self.saved_cents, 0)

    @property
    def active_monthly_cents(self) -> int:
        """A finished goal no longer needs money each month."""
        return self.monthly_cents if self.remaining_cents else 0


@dataclass(frozen=True)
class GoalProjection:
    status: GoalStatus
    percent: int
    remaining_cents: int
    required_monthly_cents: int | None
    projected_date: date | None


def months_to_cover(amount_cents: int, monthly_cents: int) -> int | None:
    """Whole months needed, or None if it never happens or takes longer than fifty years."""
    if amount_cents <= 0:
        return 0
    if monthly_cents <= 0:
        return None
    months = ceil_div(amount_cents, monthly_cents)
    return months if months <= MAX_MONTHS else None


def required_monthly(goal: Goal, today: date) -> int | None:
    """The monthly amount that meets the deadline. None without a deadline still ahead."""
    if goal.deadline is None or goal.deadline <= today or not goal.remaining_cents:
        return None
    return ceil_div(goal.remaining_cents, max(whole_months_between(today, goal.deadline), 1))


def finish_date(goal: Goal, today: date) -> date | None:
    months = months_to_cover(goal.remaining_cents, goal.monthly_cents)
    return None if months is None else add_months(today, months)


def project_goal(goal: Goal, today: date) -> GoalProjection:
    done = goal.remaining_cents == 0
    projected = None if done else finish_date(goal, today)
    return GoalProjection(
        status=_status(goal, today, projected),
        percent=min(goal.saved_cents * 100 // goal.target_cents, 100),
        remaining_cents=goal.remaining_cents,
        required_monthly_cents=required_monthly(goal, today),
        projected_date=projected,
    )


def _status(goal: Goal, today: date, projected: date | None) -> GoalStatus:
    if goal.remaining_cents == 0:
        return GoalStatus.DONE
    if goal.deadline is not None and goal.deadline <= today:
        return GoalStatus.OVERDUE
    if goal.monthly_cents == 0:
        return GoalStatus.NO_PLAN
    if projected is None or (goal.deadline is not None and projected > goal.deadline):
        return GoalStatus.BEHIND
    return GoalStatus.ON_TRACK
