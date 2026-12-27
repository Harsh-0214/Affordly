"""Rate limits counted in the database, so every copy of the API shares them."""

from collections.abc import Awaitable, Callable
from datetime import timedelta

from fastapi import Request
from limits import RateLimitItem, parse
from sqlalchemy import case, func
from sqlalchemy.dialects.postgresql import insert

from affordly.auth import CurrentUser, digest
from affordly.config import get_settings
from affordly.db import get_engine
from affordly.errors import AppError
from affordly.models import RateLimitCount


def client_ip(request: Request) -> str:
    """Read the address added by a proxy we trust, not one the caller could have made up."""
    hops = get_settings().trusted_proxy_hops
    forwarded = [p.strip() for p in request.headers.get("x-forwarded-for", "").split(",") if p]
    if hops and len(forwarded) >= hops:
        return forwarded[-hops]
    return request.client.host if request.client else "unknown"


async def _count_hit(limit: RateLimitItem, name: str, key: str) -> int:
    """Hits since the first one in this window. One statement, so requests cannot race."""
    resets_at = func.now() + timedelta(seconds=limit.get_expiry())
    is_over = RateLimitCount.resets_at <= func.now()
    statement = (
        insert(RateLimitCount)
        .values(key_digest=digest(f"{name}:{key}"), hits=1, resets_at=resets_at)
        .on_conflict_do_update(
            index_elements=[RateLimitCount.key_digest],
            set_={
                "hits": case((is_over, 1), else_=RateLimitCount.hits + 1),
                "resets_at": case((is_over, resets_at), else_=RateLimitCount.resets_at),
            },
        )
        .returning(RateLimitCount.hits)
    )
    # Its own transaction, so a try still counts when the request it belongs to fails.
    async with get_engine().begin() as connection:
        return (await connection.execute(statement)).scalar_one()


async def check_limit(limit: RateLimitItem, name: str, key: str) -> None:
    if get_settings().rate_limits_enabled and await _count_hit(limit, name, key) > limit.amount:
        raise AppError(
            429, "too_many_requests", "Too many tries. Wait a few minutes and try again."
        )


def limit_by_ip(name: str, rate: str) -> Callable[[Request], Awaitable[None]]:
    limit = parse(rate)

    async def dependency(request: Request) -> None:
        await check_limit(limit, name, client_ip(request))

    return dependency


def limit_by_person(name: str, rate: str) -> Callable[[CurrentUser], Awaitable[None]]:
    limit = parse(rate)

    async def dependency(user: CurrentUser) -> None:
        await check_limit(limit, name, str(user.id))

    return dependency
