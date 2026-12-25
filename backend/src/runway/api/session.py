from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel

from runway.api.fields import TimeZone
from runway.auth import Manager, Session, Strategy, UserCreate, UserRead, backend, users
from runway.config import Settings, get_settings
from runway.rate_limit import limit_by_ip
from runway.services.demo import create_demo_user

router = APIRouter()
router.include_router(
    users.get_auth_router(backend),
    prefix="/auth",
    tags=["session"],
    dependencies=[Depends(limit_by_ip("login", "20 per 5 minutes"))],
)
router.include_router(
    users.get_register_router(UserRead, UserCreate),
    prefix="/auth",
    tags=["session"],
    dependencies=[Depends(limit_by_ip("register", "10 per hour"))],
)


class DemoRequest(BaseModel):
    time_zone: TimeZone = "America/Toronto"


@router.post(
    "/demo",
    status_code=204,
    tags=["session"],
    dependencies=[Depends(limit_by_ip("demo", "10 per hour"))],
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
