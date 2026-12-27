import uuid
from datetime import date

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict

from affordly.api.fields import AnyCategory, Cents, MonthText, ShortName
from affordly.api.investments import HoldingRead
from affordly.auth import CurrentUser, Session
from affordly.domain.accounts import OWED, AccountKind, total_owed, total_owned, total_spendable
from affordly.domain.balance_history import NoLine
from affordly.services import ledger
from affordly.services.account_detail import AccountSummary, account_detail, summaries
from affordly.services.accounts import AccountDetails, balances, forget_balance, save_account
from affordly.services.snapshot import today_for

router = APIRouter(prefix="/accounts", tags=["accounts"])


class AccountInput(BaseModel):
    """For a card or a loan, the balance is what is owed."""

    name: ShortName
    kind: AccountKind
    balance_cents: Cents
    is_spendable: bool = False


class GapRead(BaseModel):
    """Days with no transactions, where a statement is probably missing."""

    model_config = ConfigDict(from_attributes=True)

    first_day: date
    last_day: date


class PointRead(BaseModel):
    """The balance at the end of a day."""

    model_config = ConfigDict(from_attributes=True)

    day: date
    cents: int


class ProgressRead(BaseModel):
    """How the balance moved lately. Without a line, only balances the person gave us."""

    model_config = ConfigDict(from_attributes=True)

    points: list[PointRead]
    is_line: bool
    change_cents: int


class AccountRead(BaseModel):
    id: uuid.UUID
    name: str
    kind: AccountKind
    is_owed: bool
    is_spendable: bool
    balance_cents: int | None
    balance_updated_on: date | None
    transaction_count: int
    gaps: list[GapRead]
    progress: ProgressRead | None


class HistoryRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    known: list[PointRead]
    lines: list[list[PointRead]]
    reason: NoLine | None


class MonthFlowRead(BaseModel):
    month: MonthText
    in_cents: int
    out_cents: int


class CategorySpendingRead(BaseModel):
    category: AnyCategory
    cents: int


class HeldRead(HoldingRead):
    gain_cents: int | None


class AccountDetailRead(AccountRead):
    history: HistoryRead
    months: list[MonthFlowRead]
    categories: list[CategorySpendingRead]
    first_day: date | None
    last_day: date | None
    holdings: list[HeldRead]


class AccountList(BaseModel):
    accounts: list[AccountRead]
    owned_cents: int
    spendable_cents: int
    put_away_cents: int
    owed_cents: int
    net_cents: int


def _summary(summary: AccountSummary) -> AccountRead:
    account = summary.account
    return AccountRead(
        id=account.id,
        name=account.name,
        kind=AccountKind(account.kind),
        is_owed=account.kind in OWED,
        is_spendable=account.is_spendable,
        balance_cents=account.balance_cents,
        balance_updated_on=account.balance_updated_on,
        transaction_count=summary.transaction_count,
        gaps=[GapRead.model_validate(gap) for gap in summary.gaps],
        progress=summary.progress and ProgressRead.model_validate(summary.progress),
    )


@router.get("")
async def read_accounts(user: CurrentUser, session: Session) -> AccountList:
    found = await summaries(session, user.id, today_for(user))
    known = balances([summary.account for summary in found])
    owned, owed, spendable = total_owned(known), total_owed(known), total_spendable(known)
    return AccountList(
        accounts=[_summary(summary) for summary in found],
        owned_cents=owned,
        spendable_cents=spendable,
        put_away_cents=owned - spendable,
        owed_cents=owed,
        net_cents=owned - owed,
    )


@router.get("/{account_id}")
async def read_account(
    account_id: uuid.UUID, user: CurrentUser, session: Session
) -> AccountDetailRead:
    detail = await account_detail(session, user.id, account_id, today_for(user))
    return AccountDetailRead(
        **_summary(detail.summary).model_dump(),
        history=HistoryRead.model_validate(detail.history),
        months=[
            MonthFlowRead(month=str(m.month), in_cents=m.in_cents, out_cents=m.out_cents)
            for m in detail.months
        ],
        categories=[
            CategorySpendingRead(category=category, cents=cents)
            for category, cents in detail.categories
        ],
        first_day=detail.first_day,
        last_day=detail.last_day,
        holdings=[
            HeldRead(
                **HoldingRead.model_validate(item).model_dump(),
                gain_cents=None if item.cost_cents is None else item.value_cents - item.cost_cents,
            )
            for item in detail.holdings
        ],
    )


def _details(body: AccountInput) -> AccountDetails:
    spendable = body.is_spendable and body.kind not in OWED
    return AccountDetails(body.name, body.kind, body.balance_cents, spendable)


@router.post("", status_code=204)
async def create_account(body: AccountInput, user: CurrentUser, session: Session) -> None:
    await save_account(session, user.id, _details(body), today_for(user))
    await session.commit()


@router.put("/{account_id}", status_code=204)
async def update_account(
    account_id: uuid.UUID, body: AccountInput, user: CurrentUser, session: Session
) -> None:
    await save_account(session, user.id, _details(body), today_for(user), account_id)
    await session.commit()


@router.delete("/{account_id}", status_code=204)
async def remove_account(account_id: uuid.UUID, user: CurrentUser, session: Session) -> None:
    """Removes the account and every transaction in it, so a bad import can be undone."""
    await ledger.remove_account(session, user.id, account_id)
    await session.commit()


@router.delete("/{account_id}/balances/{day}", status_code=204)
async def remove_balance(
    account_id: uuid.UUID, day: date, user: CurrentUser, session: Session
) -> None:
    """Forget a balance that was wrong, so the days around it are worked out without it."""
    await forget_balance(session, user.id, account_id, day)
    await session.commit()
