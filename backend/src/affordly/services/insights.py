import uuid
from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date

from sqlalchemy.ext.asyncio import AsyncSession

from affordly.domain.categories import Category
from affordly.domain.gaps import Gap, find_gaps
from affordly.domain.ledger import Entry
from affordly.domain.periods import Month
from affordly.domain.recurring import RecurringCharge
from affordly.domain.sides import well_spent
from affordly.domain.spending import (
    MonthComparison,
    MonthTotals,
    TypicalMonth,
    available_months,
    compare_with_previous,
    month_grid,
    monthly_totals,
)
from affordly.domain.tips import Limit, Tip, TipInput, find_tips
from affordly.domain.watch import big_purchase, double_charge
from affordly.models import Account
from affordly.services.budget import chosen_limits
from affordly.services.ledger import list_accounts
from affordly.services.sides import load_judge
from affordly.services.snapshot import load_snapshot
from affordly.services.worth import load_review


@dataclass(frozen=True)
class Overview:
    months: list[Month]
    comparison: MonthComparison
    typical: TypicalMonth
    recurring: list[RecurringCharge]
    unsorted_count: int
    data_through: date
    tips: list[Tip]
    history: list[MonthTotals]


def _newest_gap(accounts: Sequence[Account], entries: Sequence[Entry]) -> tuple[str, Gap] | None:
    days: dict[str, list[date]] = defaultdict(list)
    for entry in entries:
        days[entry.account_id].append(entry.posted_on)
    found = [
        (account.name, gap)
        for account in accounts
        for gap in find_gaps(days.get(str(account.id), []))
    ]
    return max(found, key=lambda pair: pair[1].last_day, default=None)


def _oldest_balance(accounts: Sequence[Account]) -> tuple[str, date] | None:
    known = [(a.name, a.balance_updated_on) for a in accounts if a.balance_updated_on]
    return min(known, key=lambda pair: pair[1], default=None)


async def build_overview(
    session: AsyncSession, user_id: uuid.UUID, month: Month | None, today: date
) -> Overview | None:
    """None means there is nothing to show yet."""
    money = await load_snapshot(session, user_id, today)
    if money.data_through is None:
        return None
    months = available_months(money.entries)
    review = await load_review(session, user_id, money)
    chosen = month or months[0]
    accounts = await list_accounts(session, user_id)
    unsorted_count = sum(entry.category == Category.UNCATEGORIZED for entry in money.entries)
    unsorted_shops = {
        e.merchant for e in money.entries if e.category == Category.UNCATEGORIZED and not e.split_id
    }
    comparison = compare_with_previous(money.entries, chosen)
    limits = []
    if chosen == months[0]:
        spent = {change.category: change.current_cents for change in comparison.categories}
        limits = [
            Limit(category, cents, spent.get(category, 0))
            for category, cents in (await chosen_limits(session, user_id)).items()
        ]
    return Overview(
        months=months,
        comparison=comparison,
        typical=money.typical,
        recurring=money.recurring,
        unsorted_count=unsorted_count,
        data_through=money.data_through,
        tips=find_tips(
            TipInput(
                comparison=comparison,
                grid=month_grid(money.entries),
                typical=money.typical.by_category,
                recurring=money.recurring,
                income_cents=money.income_cents,
                goals=money.goals,
                as_of=today,
                wasted_monthly_cents=review.waste_cents,
                unsorted_shops=len(unsorted_shops),
                limits=limits,
                double_charge=double_charge(money.entries, chosen),
                big_purchase=big_purchase(money.entries, chosen),
                missing=_newest_gap(accounts, money.entries),
                oldest_balance=_oldest_balance(accounts),
                well_spent=well_spent(
                    [e for e in money.entries if Month.of(e.posted_on) == chosen],
                    await load_judge(session, user_id),
                ),
            )
        ),
        history=monthly_totals(money.entries),
    )
