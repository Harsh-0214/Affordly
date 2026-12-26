from datetime import UTC, datetime, timedelta

import pytest
from httpx import AsyncClient
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from affordly.api.transactions import IMPORT_RATE
from affordly.config import get_settings
from affordly.models import RateLimitCount
from affordly.services.demo import delete_expired
from tests.integration.conftest import NewClient
from tests.integration.test_imports import request

BLOCKED = 429


@pytest.fixture(autouse=True)
def limits_on(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(get_settings(), "rate_limits_enabled", True)


async def guess(client: AsyncClient, email: str, address: str = "") -> int:
    headers = {"X-Forwarded-For": address} if address else {}
    response = await client.post(
        "/api/auth/login", data={"username": email, "password": "guess"}, headers=headers
    )
    return response.status_code


async def test_guessing_one_account_is_stopped_whatever_address_is_claimed(
    client: AsyncClient,
) -> None:
    tries = [await guess(client, "Alice@example.com", f"9.9.9.{n}") for n in range(21)]
    assert tries == [400] * 20 + [BLOCKED]
    assert await guess(client, "alice@example.com ") == BLOCKED
    assert await guess(client, "someone-else@example.com") == 400


async def test_made_up_addresses_do_not_help_unless_a_proxy_is_trusted(client: AsyncClient) -> None:
    tries = [await guess(client, f"{n}@example.com", f"9.9.9.{n}") for n in range(61)]
    assert tries[-1] == BLOCKED


async def test_the_address_added_by_a_trusted_proxy_is_used(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(get_settings(), "trusted_proxy_hops", 1)
    for n in range(61):
        last = await guess(client, f"{n}@example.com", f"9.9.9.{n}, 5.5.5.5")
    assert last == BLOCKED
    assert await guess(client, "x@example.com", "9.9.9.1, 6.6.6.6") == 400


async def test_one_busy_person_does_not_block_another(new_client: NewClient) -> None:
    busy, other = new_client(), new_client()
    for client in (busy, other):
        await client.post("/api/demo", json={})
    preview = {"content": request()["content"]}
    for _ in range(int(IMPORT_RATE.split()[0]) + 1):
        last = await busy.post("/api/imports/preview", json=preview)
    assert last.status_code == BLOCKED
    assert last.json()["error"]["code"] == "too_many_requests"
    assert (await other.post("/api/imports/preview", json=preview)).status_code == 200


async def test_password_checks_inside_an_account_are_limited(client: AsyncClient) -> None:
    await client.post("/api/auth/register", json={"email": "a@example.com", "password": "x" * 12})
    await client.post("/api/auth/login", data={"username": "a@example.com", "password": "x" * 12})
    tries = [
        (await client.post("/api/me/delete", json={"password": "guess"})).status_code
        for _ in range(11)
    ]
    assert tries == [422] * 10 + [BLOCKED]


async def test_counts_start_again_once_the_time_is_up(
    client: AsyncClient, db: AsyncSession
) -> None:
    for _ in range(21):
        last = await guess(client, "alice@example.com")
    assert last == BLOCKED
    past = datetime.now(UTC) - timedelta(seconds=1)
    await db.execute(update(RateLimitCount).values(resets_at=past))
    await db.commit()
    tries = [await guess(client, "alice@example.com") for _ in range(21)]
    assert tries == [400] * 20 + [BLOCKED]


async def test_only_finished_counts_are_cleaned_up(client: AsyncClient, db: AsyncSession) -> None:
    await guess(client, "alice@example.com")
    count = select(func.count()).select_from(RateLimitCount)
    now = datetime.now(UTC)
    await delete_expired(db, now, session_days=14)
    assert await db.scalar(count) == 2
    await delete_expired(db, now + timedelta(hours=1), session_days=14)
    assert await db.scalar(count) == 0
