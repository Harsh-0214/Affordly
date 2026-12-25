"""In-memory rate limits. Counts are per process, which suits a single API process."""

from collections.abc import Awaitable, Callable

from fastapi import Request
from limits import RateLimitItem, parse
from limits.aio.storage import MemoryStorage
from limits.aio.strategies import MovingWindowRateLimiter

from affordly.auth import CurrentUser
from affordly.config import get_settings
from affordly.errors import AppError

_limiter = MovingWindowRateLimiter(MemoryStorage())


def client_ip(request: Request) -> str:
    """Read the address added by a proxy we trust, not one the caller could have made up."""
    hops = get_settings().trusted_proxy_hops
    forwarded = [p.strip() for p in request.headers.get("x-forwarded-for", "").split(",") if p]
    if hops and len(forwarded) >= hops:
        return forwarded[-hops]
    return request.client.host if request.client else "unknown"


async def check_limit(limit: RateLimitItem, name: str, key: str) -> None:
    if get_settings().rate_limits_enabled and not await _limiter.hit(limit, name, key):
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
