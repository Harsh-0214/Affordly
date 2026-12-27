import uuid
from collections.abc import AsyncIterator
from functools import lru_cache
from typing import Any

from sqlalchemy import URL, make_url
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from affordly.config import get_settings


def connection_options(database_url: str) -> tuple[URL, dict[str, Any]]:
    """Turn the kind of address hosted databases hand out into one asyncpg accepts."""
    url = make_url(database_url).set(drivername="postgresql+asyncpg")
    options: dict[str, Any] = {}
    if sslmode := url.query.get("sslmode"):
        options["ssl"] = sslmode
    if "-pooler." in (url.host or ""):
        # A transaction pooler shares connections, so prepared statements cannot be reused.
        options["statement_cache_size"] = 0
        options["prepared_statement_cache_size"] = 0
        options["prepared_statement_name_func"] = lambda: f"__asyncpg_{uuid.uuid4()}__"
    return url.difference_update_query(["sslmode", "channel_binding"]), options


@lru_cache
def get_engine() -> AsyncEngine:
    url, options = connection_options(str(get_settings().database_url))
    # hide_parameters keeps transaction text and amounts out of error logs.
    return create_async_engine(url, connect_args=options, hide_parameters=True, pool_pre_ping=True)


async def get_session() -> AsyncIterator[AsyncSession]:
    async with async_sessionmaker(get_engine(), expire_on_commit=False)() as session:
        yield session
