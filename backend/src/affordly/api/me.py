from enum import StrEnum
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Response
from fastapi_users import InvalidPasswordException
from limits import parse
from pydantic import BaseModel, Field, StringConstraints, field_validator

from affordly.api.assistant import MaybeAssistant
from affordly.api.fields import TimeZone
from affordly.auth import MAX_PASSWORD_LENGTH, CurrentUser, Manager, Session, Strategy, backend
from affordly.errors import AppError
from affordly.models import User
from affordly.rate_limit import check_limit, limit_by_person
from affordly.services.account import (
    delete_account,
    end_all_sessions,
    export_everything,
    export_transactions,
)
from affordly.services.sorting import catch_up

router = APIRouter(prefix="/me", tags=["me"])

limit_exports = limit_by_person("export", "20 per hour")
PASSWORD_TRIES = parse("10 per 15 minutes")

type Password = Annotated[str, StringConstraints(max_length=MAX_PASSWORD_LENGTH)]


class OverviewPart(StrEnum):
    SAFE = "safe"
    BALANCES = "balances"
    NOTICED = "noticed"
    CATEGORIES = "categories"
    BILLS = "bills"
    CHART = "chart"
    KEPT = "kept"
    INVESTMENTS = "investments"
    GOALS = "goals"


class Me(BaseModel):
    email: str | None
    is_demo: bool
    time_zone: str
    ai_available: bool
    ai_enabled: bool
    overview_layout: list[OverviewPart] | None
    """None means the usual layout."""
    app_colour: str | None
    """None means the usual green."""


class MeUpdate(BaseModel):
    time_zone: TimeZone | None = None
    ai_enabled: bool | None = None
    overview_layout: Annotated[list[OverviewPart], Field(max_length=len(OverviewPart))] | None = (
        None
    )
    app_colour: Annotated[str, Field(pattern=r"^#[0-9a-f]{6}$")] | None = None
    """Send null to go back to green."""

    @field_validator("overview_layout")
    @classmethod
    def each_part_once(cls, parts: list[OverviewPart] | None) -> list[OverviewPart] | None:
        return None if parts is None else list(dict.fromkeys(parts))


class PasswordChange(BaseModel):
    current_password: Password
    new_password: Password


class DeleteRequest(BaseModel):
    password: Password | None = None
    """Not needed for the demo, which has no password."""


@router.get("")
async def read_me(user: CurrentUser, session: Session, assistant: MaybeAssistant) -> Me:
    """The app asks this before it shows anything, so sorting is up to date on every page."""
    await catch_up(session, user)
    return Me(
        email=None if user.is_demo else user.email,
        is_demo=user.is_demo,
        time_zone=user.time_zone,
        ai_available=assistant is not None,
        ai_enabled=user.ai_enabled,
        overview_layout=None
        if user.overview_layout is None
        else [OverviewPart(part) for part in user.overview_layout if part in set(OverviewPart)],
        app_colour=user.app_colour,
    )


@router.patch("")
async def update_me(
    body: MeUpdate, user: CurrentUser, session: Session, assistant: MaybeAssistant
) -> Me:
    if body.time_zone is not None:
        user.time_zone = body.time_zone
    if body.ai_enabled is not None:
        user.ai_enabled = body.ai_enabled
    if body.overview_layout is not None:
        user.overview_layout = [part.value for part in body.overview_layout]
    if "app_colour" in body.model_fields_set:
        user.app_colour = body.app_colour
    session.add(user)
    await session.commit()
    return await read_me(user, session, assistant)


async def _check_password(user: User, manager: Manager, password: str, field: str) -> None:
    await check_limit(PASSWORD_TRIES, "password", str(user.id))
    matches, _ = manager.password_helper.verify_and_update(password, user.hashed_password)
    if not matches:
        raise AppError(422, "wrong_password", "That is not your current password.", field=field)


@router.post("/password", status_code=204)
async def change_password(
    body: PasswordChange, user: CurrentUser, session: Session, manager: Manager, strategy: Strategy
) -> Response:
    """Signs out every other device, in case the old password was known to someone else."""
    if user.is_demo:
        raise AppError(409, "demo_account", "The demo has no password.")
    await _check_password(user, manager, body.current_password, "current_password")
    try:
        await manager.validate_password(body.new_password, user)
    except InvalidPasswordException as exc:
        raise AppError(422, "invalid_input", str(exc.reason), field="new_password") from exc
    user.hashed_password = manager.password_helper.hash(body.new_password)
    session.add(user)
    await end_all_sessions(session, user.id)
    await session.commit()
    return await backend.login(strategy, user)


@router.get("/export", dependencies=[Depends(limit_exports)])
async def export_all(user: CurrentUser, session: Session, response: Response) -> dict[str, Any]:
    response.headers["Content-Disposition"] = 'attachment; filename="affordly.json"'
    return await export_everything(session, user)


@router.get("/export/transactions", dependencies=[Depends(limit_exports)])
async def export_csv(user: CurrentUser, session: Session) -> Response:
    return Response(
        await export_transactions(session, user.id),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="affordly-transactions.csv"'},
    )


@router.post("/delete", status_code=204)
async def delete_me(
    body: DeleteRequest, user: CurrentUser, session: Session, manager: Manager
) -> Response:
    if not user.is_demo:
        await _check_password(user, manager, body.password or "", "password")
    await delete_account(session, user.id)
    await session.commit()
    return await backend.transport.get_logout_response()
