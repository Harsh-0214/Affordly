import uuid
from datetime import date

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict

from affordly.api.fields import Cents, ShortName
from affordly.auth import CurrentUser, Session
from affordly.domain.accounts import OWED, AccountKind, total_owed, total_owned, total_spendable
from affordly.domain.gaps import find_gaps
from affordly.services import ledger
from affordly.services.accounts import AccountDetails, balances, save_account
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


class AccountList(BaseModel):
    accounts: list[AccountRead]
    owned_cents: int
    spendable_cents: int
    put_away_cents: int
    owed_cents: int
    net_cents: int


@router.get("")
async def read_accounts(user: CurrentUser, session: Session) -> AccountList:
    accounts = await ledger.list_accounts(session, user.id)
    days = await ledger.days_by_account(session, user.id)
    known = balances(accounts)
    owned, owed, spendable = total_owned(known), total_owed(known), total_spendable(known)
    return AccountList(
        accounts=[
            AccountRead(
                id=account.id,
                name=account.name,
                kind=AccountKind(account.kind),
                is_owed=account.kind in OWED,
                is_spendable=account.is_spendable,
                balance_cents=account.balance_cents,
                balance_updated_on=account.balance_updated_on,
                transaction_count=len(days.get(account.id, [])),
                gaps=[GapRead.model_validate(gap) for gap in find_gaps(days.get(account.id, []))],
            )
            for account in accounts
        ],
        owned_cents=owned,
        spendable_cents=spendable,
        put_away_cents=owned - spendable,
        owed_cents=owed,
        net_cents=owned - owed,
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
