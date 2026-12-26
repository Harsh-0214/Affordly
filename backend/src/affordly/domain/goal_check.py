"""Does a purchase leave a goal on time? Joins the affordability answer to one goal."""

from dataclasses import dataclass
from datetime import date
from enum import StrEnum

from affordly.domain.affordability import Answer, Verdict
from affordly.domain.goals import Goal, finish_date
from affordly.domain.periods import whole_months_between


class GoalOutcome(StrEnum):
    NO_DATE = "no_date"
    ON_TIME = "on_time"
    NEEDS_TOP_UP = "needs_top_up"
    """Both fit, but only if some of the money still free after buying goes to the goal."""
    PURCHASE_BLOCKS = "purchase_blocks"
    """Free money could fill the gap in the goal, but not after buying this."""
    LATE_ANYWAY = "late_anyway"


@dataclass(frozen=True)
class GoalCheck:
    outcome: GoalOutcome
    needed_by: date | None
    finish_date: date | None
    shortfall_cents: int
    """What the planned monthly saving leaves missing on the date."""


def check_goal(answer: Answer, goal: Goal, needed_by: date | None, today: date) -> GoalCheck:
    """The date in the question comes first, then the goal's own deadline."""
    by = needed_by or goal.deadline
    finish = finish_date(goal, today)
    if by is None:
        return GoalCheck(GoalOutcome.NO_DATE, None, finish, 0)
    saved_by_then = goal.active_monthly_cents * whole_months_between(today, by)
    shortfall = max(goal.remaining_cents - saved_by_then, 0)
    if shortfall == 0:
        outcome = GoalOutcome.ON_TIME
    elif shortfall <= answer.spare_now_cents - answer.price_cents:
        outcome = GoalOutcome.NEEDS_TOP_UP
    elif shortfall <= answer.spare_now_cents:
        outcome = GoalOutcome.PURCHASE_BLOCKS
    else:
        outcome = GoalOutcome.LATE_ANYWAY
    return GoalCheck(outcome, by, finish, shortfall)


def verdict_with_goal(answer: Answer, check: GoalCheck) -> Verdict:
    if check.outcome in {GoalOutcome.PURCHASE_BLOCKS, GoalOutcome.LATE_ANYWAY}:
        return Verdict.NO
    return answer.verdict
