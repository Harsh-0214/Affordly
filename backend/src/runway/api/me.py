from fastapi import APIRouter
from pydantic import BaseModel

from runway.api.fields import TimeZone
from runway.auth import CurrentUser, Session

router = APIRouter(prefix="/me", tags=["me"])


class Me(BaseModel):
    email: str | None
    is_demo: bool
    time_zone: str


class MeUpdate(BaseModel):
    time_zone: TimeZone | None = None


@router.get("")
async def read_me(user: CurrentUser) -> Me:
    return Me(
        email=None if user.is_demo else user.email, is_demo=user.is_demo, time_zone=user.time_zone
    )


@router.patch("")
async def update_me(body: MeUpdate, user: CurrentUser, session: Session) -> Me:
    if body.time_zone is not None:
        user.time_zone = body.time_zone
    session.add(user)
    await session.commit()
    return await read_me(user)
