import uuid
from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Depends
from limits import parse
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator

from affordly.api.fields import Cents, ShortName
from affordly.auth import CurrentUser, Session
from affordly.config import get_settings
from affordly.domain.accounts import INVESTABLE, AccountKind
from affordly.quotes import FakeQuotes, Quotes, YahooQuotes
from affordly.rate_limit import check_limit
from affordly.services.investments import (
    HoldingDetails,
    list_holdings,
    load_history,
    save_holdings,
)
from affordly.services.prices import look_up, update_prices, usd_rate
from affordly.services.snapshot import today_for


def get_quotes() -> Quotes | None:
    mode = get_settings().price_mode
    if mode == "off":
        return None
    return FakeQuotes() if mode == "fake" else YahooQuotes()


LOOK_UPS = parse("120 per hour")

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
    priced_on: date | None
    listing: str | None
    """Whose price it follows, such as XEQT.TO. Empty when we looked and nothing fits."""
    day_change_cents: int | None
    day_change_on: date | None
    """The last trading day, and how much it moved the value."""


class PricesRead(BaseModel):
    updated: int


class PriceChoice(BaseModel):
    listing: str
    price_cents: int
    """One share, in Canadian dollars."""


class PriceChoices(BaseModel):
    choices: list[PriceChoice]


class UsdRate(BaseModel):
    rate: float | None
    """Canadian dollars for one US dollar. None when we cannot tell."""


class InvestmentAccount(BaseModel):
    id: uuid.UUID
    name: str
    kind: AccountKind
    balance_cents: int | None
    updated_on: date | None
    holdings: list[HoldingRead]


class ValuePoint(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    day: date
    cents: int


class Investments(BaseModel):
    accounts: list[InvestmentAccount]
    history: list[ValuePoint]
    """All of the accounts together, on each day we know something new. Oldest first."""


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
        ],
        history=[
            ValuePoint.model_validate(point) for point in await load_history(session, user.id)
        ],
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


@router.post("/prices")
async def refresh_prices(
    user: CurrentUser, session: Session, quotes: Annotated[Quotes | None, Depends(get_quotes)]
) -> PricesRead:
    """The app asks when it opens. The demo keeps its made-up prices."""
    if quotes is None or user.is_demo:
        return PricesRead(updated=0)
    today = today_for(user)
    updated = await update_prices(session, user.id, quotes, today=today, at=datetime.now(UTC))
    return PricesRead(updated=updated)


@router.get("/usd-rate")
async def read_usd_rate(
    user: CurrentUser, quotes: Annotated[Quotes | None, Depends(get_quotes)]
) -> UsdRate:
    if quotes is None:
        return UsdRate(rate=None)
    await check_limit(LOOK_UPS, "price", str(user.id))
    rate = await usd_rate(quotes, today_for(user))
    return UsdRate(rate=float(rate) if rate else None)


@router.get("/prices/{symbol}")
async def read_price(
    symbol: Symbol, user: CurrentUser, quotes: Annotated[Quotes | None, Depends(get_quotes)]
) -> PriceChoices:
    """More than one when the same letters are different companies. None when we cannot tell."""
    if quotes is None:
        return PriceChoices(choices=[])
    await check_limit(LOOK_UPS, "price", str(user.id))
    found = await look_up(quotes, symbol, today_for(user))
    return PriceChoices(
        choices=[PriceChoice(listing=listing, price_cents=cents) for listing, cents in found]
    )
