"""Keeps holdings worth what they are worth now, so nobody has to type it in again."""

import asyncio
import uuid
from datetime import date, datetime, timedelta
from decimal import Decimal

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from affordly.domain.prices import QUIET_DAYS, USD_RATE, Chart, choices, follow, listings_for
from affordly.models import Account, Holding
from affordly.quotes import Quotes, QuotesDown
from affordly.services.accounts import record_balance

LOOK_AGAIN = timedelta(hours=1)
NO_LISTING = ""
"""We looked and nothing fits. None means that we never got an answer."""


async def _charts(
    quotes: Quotes, holdings: list[Holding]
) -> tuple[dict[str, Chart | None], set[str]]:
    """Each listing is asked for once, even when several accounts hold it."""
    since: dict[str, date] = {}
    for holding in holdings:
        day = (holding.priced_on or date.max) - timedelta(days=QUIET_DAYS)
        for listing in (*_candidates(holding), USD_RATE):
            since[listing] = min(day, since.get(listing, day))
    answers = await asyncio.gather(
        *(quotes.chart(listing, day) for listing, day in since.items()), return_exceptions=True
    )
    charts: dict[str, Chart | None] = {}
    unanswered = set()
    for listing, answer in zip(since, answers, strict=True):
        if isinstance(answer, QuotesDown):
            unanswered.add(listing)
        elif isinstance(answer, BaseException):
            raise answer
        else:
            charts[listing] = answer
    return charts, unanswered


def _candidates(holding: Holding) -> list[str]:
    return [holding.listing] if holding.listing else listings_for(holding.symbol)


async def usd_rate(quotes: Quotes, today: date) -> Decimal | None:
    """Canadian dollars for one US dollar, or None when nobody answers."""
    try:
        chart = await quotes.chart(USD_RATE, today - timedelta(days=QUIET_DAYS))
    except QuotesDown:
        return None
    rate = chart.on(today) if chart else None
    return rate and rate.quantize(Decimal("0.0001"))


async def look_up(quotes: Quotes, symbol: str, today: date) -> list[tuple[str, int]]:
    """What one share costs in Canadian cents, on each market that has this symbol."""
    since = today - timedelta(days=QUIET_DAYS)
    listings = listings_for(symbol)
    answers = await asyncio.gather(
        *(quotes.chart(listing, since) for listing in (*listings, USD_RATE)),
        return_exceptions=True,
    )
    for answer in answers:
        if isinstance(answer, BaseException) and not isinstance(answer, QuotesDown):
            raise answer
    *charts, usd = (answer if isinstance(answer, Chart) else None for answer in answers)
    return choices([chart for chart in charts if chart], usd, today)


async def update_prices(
    session: AsyncSession, user_id: uuid.UUID, quotes: Quotes, *, today: date, at: datetime
) -> int:
    """How many holdings have news. Each one is looked up at most once an hour."""
    due = (
        Holding.user_id == user_id,
        Holding.quantity.is_not(None),
        Holding.priced_on.is_not(None),
        Holding.symbol != "CASH",
    )
    holdings = list(
        await session.scalars(
            select(Holding)
            .where(*due, or_(Holding.checked_at.is_(None), Holding.checked_at < at - LOOK_AGAIN))
            .with_for_update(skip_locked=True)
        )
    )
    if not holdings:
        return 0
    for holding in holdings:
        holding.checked_at = at
    asked = {holding.id: (holding.quantity, holding.value_cents) for holding in holdings}
    # Nothing is kept locked while the source takes its time.
    await session.commit()
    charts, unanswered = await _charts(quotes, holdings)

    updated = 0
    rows = await session.scalars(
        select(Holding)
        .where(Holding.id.in_(asked), Holding.user_id == user_id)
        .order_by(Holding.id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    moved: dict[uuid.UUID, int] = {}
    before: dict[uuid.UUID, date] = {}
    for holding in rows.all():
        quantity, priced_on = holding.quantity, holding.priced_on
        if quantity is None or priced_on is None:
            continue
        if asked[holding.id] != (quantity, holding.value_cents):
            continue  # The person changed it in the meantime, and they know best.
        candidates = _candidates(holding)
        found = follow(
            [chart for listing in candidates if (chart := charts.get(listing))],
            charts.get(USD_RATE),
            quantity=quantity,
            value_cents=holding.value_cents,
            priced_on=priced_on,
            as_of=today,
        )
        # A listing that did not answer may have fitted better, or be the one we follow.
        is_sure = not unanswered & {*candidates, USD_RATE}
        if not is_sure and (found is None or not holding.listing):
            continue
        if found is None:
            updated += holding.listing != NO_LISTING
            holding.listing = NO_LISTING
            continue
        change = found.value_cents - holding.value_cents
        updated += change != 0 or holding.listing != found.listing
        holding.listing = found.listing
        moved[holding.account_id] = moved.get(holding.account_id, 0) + change
        before[holding.account_id] = max(priced_on, before.get(holding.account_id, priced_on))
        holding.value_cents = found.value_cents
        holding.day_change_cents = found.change_cents
        holding.day_change_on = found.traded_on
        holding.priced_on = today
    await session.flush()
    for account_id, change in moved.items():
        await _move_balance(session, account_id, change, before[account_id], today)
    await session.commit()
    return updated


async def _move_balance(
    session: AsyncSession, account_id: uuid.UUID, change: int, priced_on: date, today: date
) -> None:
    """An account may hold more than its list says, so its balance moves by as much as the list."""
    account = await session.get(Account, account_id, with_for_update=True, populate_existing=True)
    if account is None or account.balance_cents is None:
        return
    told_later = account.balance_updated_on is not None and account.balance_updated_on > priced_on
    if told_later:
        return  # That balance already had these price changes in it.
    account.balance_cents = max(account.balance_cents + change, 0)
    account.balance_updated_on = today
    await record_balance(session, account, account.balance_cents, today)
