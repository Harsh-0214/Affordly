"""One view of a person's money, shared by every feature so their numbers always agree."""

import uuid
from dataclasses import dataclass
from datetime import UTC, date, datetime

from sqlalchemy.ext.asyncio import AsyncSession

from affordly.domain.categories import ESSENTIAL
from affordly.domain.goals import Goal
from affordly.domain.ledger import Entry
from affordly.domain.periods import today_in
from affordly.domain.recurring import RecurringCharge, find_recurring
from affordly.domain.spending import TypicalMonth, typical_month
from affordly.models import Profile, User
from affordly.services.goals import load_goals
from affordly.services.house import as_goal, load_house_plan
from affordly.services.ledger import load_entries
from affordly.services.profile import load_profile, monthly_income


@dataclass(frozen=True)
class Snapshot:
    today: date
    entries: list[Entry]
    data_through: date | None
    typical: TypicalMonth
    recurring: list[RecurringCharge]
    profile: Profile
    income_cents: int | None
    goals: list[Goal]
    house_goal: Goal | None

    @property
    def essentials_cents(self) -> int:
        by_category = self.typical.by_category
        return sum(cents for category, cents in by_category.items() if category in ESSENTIAL)

    @property
    def all_goals(self) -> list[Goal]:
        return [*self.goals, self.house_goal] if self.house_goal else self.goals

    @property
    def goal_saving_cents(self) -> int:
        return sum(goal.active_monthly_cents for goal in self.all_goals)

    @property
    def cushion_cents(self) -> int:
        chosen = self.profile.cushion_cents
        return self.essentials_cents if chosen is None else chosen


def today_for(user: User) -> date:
    return today_in(user.time_zone, datetime.now(UTC))


async def load_snapshot(session: AsyncSession, user_id: uuid.UUID, today: date) -> Snapshot:
    entries = await load_entries(session, user_id)
    profile = await load_profile(session, user_id)
    house_plan = await load_house_plan(session, user_id)
    data_through = max((entry.posted_on for entry in entries), default=None)
    return Snapshot(
        today=today,
        entries=entries,
        data_through=data_through,
        typical=typical_month(entries),
        recurring=find_recurring(entries, data_through) if data_through else [],
        profile=profile,
        income_cents=monthly_income(profile),
        goals=await load_goals(session, user_id),
        house_goal=as_goal(house_plan) if house_plan else None,
    )
