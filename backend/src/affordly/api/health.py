from fastapi import APIRouter
from sqlalchemy import text

from affordly.auth import Session

router = APIRouter(tags=["health"])


@router.get("/health")
async def health(session: Session) -> dict[str, str]:
    await session.execute(text("select 1"))
    return {"status": "ok"}
