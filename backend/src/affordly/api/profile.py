from datetime import date

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict

from affordly.api.fields import Cents, PositiveCents, RecentDate
from affordly.auth import CurrentUser, Session
from affordly.domain.accounts import spending_money
from affordly.domain.periods import PayFrequency
from affordly.domain.work import WorkStatus
from affordly.services.accounts import balances
from affordly.services.ledger import list_accounts
from affordly.services.profile import load_profile, monthly_income, save_profile
from affordly.services.snapshot import today_for

router = APIRouter(prefix="/profile", tags=["profile"])


class ProfileRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    pay_cents: int | None
    pay_frequency: PayFrequency | None
    next_pay_date: date | None
    cash_cents: int | None
    cash_updated_on: date | None
    cushion_cents: int | None
    work_status: WorkStatus | None
    monthly_income_cents: int | None = None
    """Zero when the person is between jobs with no regular pay. None means they have not said."""
    accounts_cash_cents: int | None = None
    """Money to spend from the person's accounts, after card debt. It replaces cash_cents."""


class ProfileUpdate(BaseModel):
    """Only the fields that are sent are changed. Null clears a field."""

    pay_cents: PositiveCents | None = None
    pay_frequency: PayFrequency | None = None
    next_pay_date: RecentDate | None = None
    cash_cents: Cents | None = None
    cushion_cents: Cents | None = None
    work_status: WorkStatus | None = None


@router.get("")
async def read_profile(user: CurrentUser, session: Session) -> ProfileRead:
    profile = await load_profile(session, user.id)
    result = ProfileRead.model_validate(profile)
    result.monthly_income_cents = monthly_income(profile)
    accounts = spending_money(balances(await list_accounts(session, user.id)))
    if accounts:
        result.accounts_cash_cents = accounts.cash_cents - accounts.card_debt_cents
    return result


@router.patch("")
async def update_profile(body: ProfileUpdate, user: CurrentUser, session: Session) -> ProfileRead:
    changes = body.model_dump(exclude_unset=True)
    if "cash_cents" in changes:
        changes["cash_updated_on"] = today_for(user)
    if "work_status" in changes:
        before = (await load_profile(session, user.id)).work_status
        if changes["work_status"] != before:
            changes["work_status_on"] = today_for(user)
    await save_profile(session, user.id, changes)
    await session.commit()
    return await read_profile(user, session)
