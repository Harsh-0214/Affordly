from collections.abc import AsyncIterator
from functools import lru_cache

from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from affordly.config import get_settings


@lru_cache
def get_engine() -> AsyncEngine:
    # hide_parameters keeps transaction text and amounts out of error logs.
    return create_async_engine(
        str(get_settings().database_url), hide_parameters=True, pool_pre_ping=True
    )


async def get_session() -> AsyncIterator[AsyncSession]:
    async with async_sessionmaker(get_engine(), expire_on_commit=False)() as session:
        yield session
