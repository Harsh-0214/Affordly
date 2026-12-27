import uuid
from datetime import date
from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator

from affordly.api.fields import Cents, ShortName
from affordly.auth import CurrentUser, Session
from affordly.domain.accounts import INVESTABLE, AccountKind
from affordly.services.investments import HoldingDetails, list_holdings, save_holdings
from affordly.services.snapshot import today_for

router = APIRouter(prefix="/investments", tags=["investments"])

type Symbol = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        to_upper=True,
        min_length=1,
        max_length=16,
        pattern=r"^[A-Za-z0-9.\-]+$",
    ),
]


class HoldingInput(BaseModel):
    """Everything is in Canadian dollars. `cost_cents` is what was paid, if known."""

    symbol: Symbol
    name: Annotated[
        str, StringConstraints(strip_whitespace=True, max_length=60, pattern=r"^[^\x00-\x1f]*$")
    ] = ""
    quantity: Annotated[Decimal, Field(gt=0, max_digits=20, decimal_places=8)] | None = None
    value_cents: Cents
    cost_cents: Cents | None = None


class HoldingRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    symbol: str
    name: str
    quantity: float | None
    value_cents: int
    cost_cents: int | None


class InvestmentAccount(BaseModel):
    id: uuid.UUID
    name: str
    kind: AccountKind
    balance_cents: int | None
    updated_on: date | None
    holdings: list[HoldingRead]


class Investments(BaseModel):
    accounts: list[InvestmentAccount]


class HoldingsInput(BaseModel):
    """All that one account holds. It is found by name, or added."""

    account_name: ShortName
    account_kind: AccountKind
    holdings: Annotated[list[HoldingInput], Field(max_length=200)]

    @field_validator("account_kind")
    @classmethod
    def can_hold(cls, kind: AccountKind) -> AccountKind:
        if kind not in INVESTABLE:
            raise ValueError("Pick a TFSA, FHSA, RRSP or investment account.")
        return kind

    @field_validator("holdings")
    @classmethod
    def once_each(cls, holdings: list[HoldingInput]) -> list[HoldingInput]:
        symbols = [holding.symbol for holding in holdings]
        for symbol in symbols:
            if symbols.count(symbol) > 1:
                raise ValueError(f"{symbol} is listed twice. Add the two together.")
        return holdings


@router.get("")
async def read_investments(user: CurrentUser, session: Session) -> Investments:
    return Investments(
        accounts=[
            InvestmentAccount(
                id=account.id,
                name=account.name,
                kind=AccountKind(account.kind),
                balance_cents=account.balance_cents,
                updated_on=account.balance_updated_on,
                holdings=[HoldingRead.model_validate(holding) for holding in holdings],
            )
            for account, holdings in await list_holdings(session, user.id)
        ]
    )


@router.put("", status_code=204)
async def write_holdings(body: HoldingsInput, user: CurrentUser, session: Session) -> None:
    await save_holdings(
        session,
        user.id,
        body.account_name,
        body.account_kind,
        [HoldingDetails(**holding.model_dump()) for holding in body.holdings],
        today_for(user),
    )
    await session.commit()
