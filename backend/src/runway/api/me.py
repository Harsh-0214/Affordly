from typing import Annotated, Any

from fastapi import APIRouter, Depends, Response
from fastapi_users import InvalidPasswordException
from limits import parse
from pydantic import BaseModel, StringConstraints

from runway.api.assistant import MaybeAssistant
from runway.api.fields import TimeZone
from runway.auth import MAX_PASSWORD_LENGTH, CurrentUser, Manager, Session, Strategy, backend
from runway.errors import AppError
from runway.models import User
from runway.rate_limit import check_limit
from runway.services.account import (
    delete_account,
    end_all_sessions,
    export_everything,
    export_transactions,
)

router = APIRouter(prefix="/me", tags=["me"])

PASSWORD_TRIES = parse("10 per 15 minutes")
EXPORTS = parse("20 per hour")

type Password = Annotated[str, StringConstraints(max_length=MAX_PASSWORD_LENGTH)]


class Me(BaseModel):
    email: str | None
    is_demo: bool
    time_zone: str
    ai_available: bool
    ai_enabled: bool


class MeUpdate(BaseModel):
    time_zone: TimeZone | None = None
    ai_enabled: bool | None = None


class PasswordChange(BaseModel):
    current_password: Password
    new_password: Password


class DeleteRequest(BaseModel):
    password: Password | None = None
    """Not needed for the demo, which has no password."""


@router.get("")
async def read_me(user: CurrentUser, assistant: MaybeAssistant) -> Me:
    return Me(
        email=None if user.is_demo else user.email,
        is_demo=user.is_demo,
        time_zone=user.time_zone,
        ai_available=assistant is not None,
        ai_enabled=user.ai_enabled,
    )


@router.patch("")
async def update_me(
    body: MeUpdate, user: CurrentUser, session: Session, assistant: MaybeAssistant
) -> Me:
    if body.time_zone is not None:
        user.time_zone = body.time_zone
    if body.ai_enabled is not None:
        user.ai_enabled = body.ai_enabled
    session.add(user)
    await session.commit()
    return await read_me(user, assistant)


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


async def _limit_exports(user: CurrentUser) -> None:
    await check_limit(EXPORTS, "export", str(user.id))


@router.get("/export", dependencies=[Depends(_limit_exports)])
async def export_all(user: CurrentUser, session: Session, response: Response) -> dict[str, Any]:
    response.headers["Content-Disposition"] = 'attachment; filename="runway.json"'
    return await export_everything(session, user)


@router.get("/export/transactions", dependencies=[Depends(_limit_exports)])
async def export_csv(user: CurrentUser, session: Session) -> Response:
    return Response(
        await export_transactions(session, user.id),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="runway-transactions.csv"'},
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
