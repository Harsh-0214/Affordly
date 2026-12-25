"""One view of a person's money, shared by every feature so their numbers always agree."""

import uuid
from dataclasses import dataclass
from datetime import UTC, date, datetime

from sqlalchemy.ext.asyncio import AsyncSession

from affordly.domain.accounts import SpendingMoney, spending_money
from affordly.domain.categories import ESSENTIAL, OwnCategory
from affordly.domain.goals import Goal
from affordly.domain.ledger import Entry
from affordly.domain.payments import PaymentPlan, plan_payments
from affordly.domain.periods import today_in
from affordly.domain.recurring import RecurringCharge, find_recurring
from affordly.domain.spending import TypicalMonth, typical_month
from affordly.models import Profile, User
from affordly.services.accounts import balances
from affordly.services.categories import list_own
from affordly.services.goals import load_goals
from affordly.services.house import as_goal, load_house_plan
from affordly.services.ledger import list_accounts, load_entries
from affordly.services.payments import load_payments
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
    payment_plan: PaymentPlan
    accounts_money: SpendingMoney | None
    own_categories: list[OwnCategory]

    @property
    def needs(self) -> frozenset[str]:
        return ESSENTIAL | {own.key for own in self.own_categories if own.is_need}

    @property
    def essentials_cents(self) -> int:
        by_category = self.typical.by_category
        return sum(cents for category, cents in by_category.items() if category in self.needs)

    @property
    def all_goals(self) -> list[Goal]:
        return [*self.goals, self.house_goal] if self.house_goal else self.goals

    @property
    def goal_saving_cents(self) -> int:
        return sum(goal.active_monthly_cents for goal in self.all_goals)

    @property
    def spending_money(self) -> SpendingMoney | None:
        """Account balances if there are any, or else the single amount the person typed.

        We ask for that amount after card debt, so nothing more comes off it.
        """
        profile = self.profile
        if self.accounts_money or profile.cash_cents is None or profile.cash_updated_on is None:
            return self.accounts_money
        return SpendingMoney(profile.cash_cents, 0, profile.cash_updated_on)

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
    recurring = find_recurring(entries, data_through) if data_through else []
    return Snapshot(
        today=today,
        entries=entries,
        data_through=data_through,
        typical=typical_month(entries),
        recurring=recurring,
        profile=profile,
        income_cents=monthly_income(profile),
        goals=await load_goals(session, user_id),
        house_goal=as_goal(house_plan) if house_plan else None,
        payment_plan=plan_payments(await load_payments(session, user_id), recurring, today),
        accounts_money=spending_money(balances(await list_accounts(session, user_id))),
        own_categories=await list_own(session, user_id),
    )
