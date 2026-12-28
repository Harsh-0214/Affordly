"""How each account has been doing, and everything about one of them."""

import uuid
from collections import defaultdict
from dataclasses import dataclass
from datetime import date

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from affordly.domain.accounts import INVESTABLE, OWED, AccountKind
from affordly.domain.balance_history import (
    History,
    MonthFlow,
    Progress,
    balance_history,
    month_flows,
    recent_progress,
)
from affordly.domain.gaps import Gap, find_gaps
from affordly.domain.ledger import rejoin
from affordly.domain.net_worth import AccountHistory, NetWorth, net_worth
from affordly.domain.spending import spent_by_category
from affordly.errors import not_found
from affordly.models import Account, BalanceRecord, Holding, Transaction
from affordly.services.ledger import list_accounts, load_entries

TOP_CATEGORIES = 6


@dataclass(frozen=True)
class AccountSummary:
    account: Account
    transaction_count: int
    gaps: list[Gap]
    progress: Progress | None
    history: History


@dataclass(frozen=True)
class AccountDetail:
    summary: AccountSummary
    history: History
    months: list[MonthFlow]
    categories: list[tuple[str, int]]
    first_day: date | None
    last_day: date | None
    holdings: list[Holding]


async def summaries(session: AsyncSession, user_id: uuid.UUID, today: date) -> list[AccountSummary]:
    """A row dated after today has not happened yet, so it says nothing about the balance."""
    by_day = await session.execute(
        select(
            Transaction.account_id,
            Transaction.posted_on,
            func.sum(Transaction.amount_cents),
            func.count(),
        )
        .where(Transaction.user_id == user_id)
        .group_by(Transaction.account_id, Transaction.posted_on)
    )
    moved: dict[uuid.UUID, dict[date, int]] = defaultdict(dict)
    days: dict[uuid.UUID, list[date]] = defaultdict(list)
    counts: dict[uuid.UUID, int] = defaultdict(int)
    for account_id, day, cents, count in by_day:
        counts[account_id] += count
        if day <= today:
            moved[account_id][day] = int(cents)
            days[account_id] += [day] * count
    known: dict[uuid.UUID, dict[date, int]] = defaultdict(dict)
    for record in await session.scalars(
        select(BalanceRecord).where(BalanceRecord.user_id == user_id)
    ):
        known[record.account_id][record.as_of] = record.cents
    found = []
    for account in await list_accounts(session, user_id):
        gaps = find_gaps(days[account.id])
        history = balance_history(
            AccountKind(account.kind), known[account.id], moved[account.id], gaps
        )
        found.append(
            AccountSummary(account, counts[account.id], gaps, recent_progress(history), history)
        )
    return found


async def load_net_worth(session: AsyncSession, user_id: uuid.UUID, today: date) -> NetWorth | None:
    return net_worth(
        [
            AccountHistory(found.account.name, found.account.kind in OWED, found.history)
            for found in await summaries(session, user_id, today)
        ],
        today,
    )


async def account_detail(
    session: AsyncSession, user_id: uuid.UUID, account_id: uuid.UUID, today: date
) -> AccountDetail:
    account = await session.scalar(
        select(Account).where(Account.id == account_id, Account.user_id == user_id)
    )
    if account is None:
        raise not_found("account")
    entries = await load_entries(session, user_id, account_id)
    rows = rejoin(entries, with_owed=True)
    records = await session.scalars(
        select(BalanceRecord).where(
            BalanceRecord.account_id == account_id, BalanceRecord.user_id == user_id
        )
    )
    past = [entry for entry in rows if entry.posted_on <= today]
    days = [entry.posted_on for entry in past]
    moved: dict[date, int] = defaultdict(int)
    for entry in past:
        moved[entry.posted_on] += entry.amount_cents
    gaps = find_gaps(days)
    kind = AccountKind(account.kind)
    history = balance_history(kind, {r.as_of: r.cents for r in records}, moved, gaps)
    first, last = min(days, default=None), max(days, default=None)
    spent = spent_by_category(entries, date.min, date.max)
    biggest = sorted(spent.items(), key=lambda item: (-item[1], item[0]))
    holdings = []
    if kind in INVESTABLE:
        holdings = list(
            await session.scalars(
                select(Holding)
                .where(Holding.account_id == account_id, Holding.user_id == user_id)
                .order_by(Holding.value_cents.desc(), Holding.symbol)
            )
        )
    return AccountDetail(
        summary=AccountSummary(account, len(rows), gaps, recent_progress(history), history),
        history=history,
        months=month_flows(entries, gaps),
        categories=[(name, cents) for name, cents in biggest if cents > 0][:TOP_CATEGORIES],
        first_day=first,
        last_day=last,
        holdings=holdings,
    )
