from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Form, HTTPException, Response
from fastapi_users.router.common import ErrorCode
from limits import parse
from pydantic import BaseModel

from affordly.api.fields import TimeZone
from affordly.auth import Manager, Session, Strategy, UserCreate, UserRead, backend, users
from affordly.config import Settings, get_settings
from affordly.rate_limit import check_limit, limit_by_ip
from affordly.services.demo import create_demo_user

router = APIRouter()

LOGINS_PER_ACCOUNT = parse("20 per 15 minutes")
LONGEST_EMAIL = 320


async def limit_logins_per_account(username: Annotated[str | None, Form()] = None) -> None:
    """Slows password guessing against one account, however many addresses it comes from."""
    if username is None:
        return
    # No real email looks like this, and the database cannot search for a null character.
    if len(username) > LONGEST_EMAIL or "\x00" in username:
        raise HTTPException(400, ErrorCode.LOGIN_BAD_CREDENTIALS)
    await check_limit(LOGINS_PER_ACCOUNT, "login-account", username.strip().lower())


router.include_router(
    users.get_auth_router(backend),
    prefix="/auth",
    tags=["session"],
    dependencies=[
        Depends(limit_by_ip("login", "60 per 5 minutes")),
        Depends(limit_logins_per_account),
    ],
)
router.include_router(
    users.get_register_router(UserRead, UserCreate),
    prefix="/auth",
    tags=["session"],
    dependencies=[Depends(limit_by_ip("register", "20 per hour"))],
)


class DemoRequest(BaseModel):
    time_zone: TimeZone = "America/Toronto"


@router.post(
    "/demo",
    status_code=204,
    tags=["session"],
    dependencies=[Depends(limit_by_ip("demo", "30 per hour"))],
)
async def start_demo(
    body: DemoRequest,
    session: Session,
    manager: Manager,
    strategy: Strategy,
    settings: Annotated[Settings, Depends(get_settings)],
) -> Response:
    user = await create_demo_user(
        session,
        manager,
        time_zone=body.time_zone,
        hours=settings.demo_hours,
        now=datetime.now(UTC),
    )
    return await backend.login(strategy, user)
