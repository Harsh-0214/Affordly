from datetime import UTC, datetime, timedelta

from httpx import AsyncClient
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from affordly.models import AccessToken, Transaction, User
from affordly.services.demo import delete_expired
from tests.integration.conftest import PASSWORD, NewClient


async def test_private_pages_need_a_login(client: AsyncClient) -> None:
    for path in ("/api/me", "/api/transactions", "/api/accounts"):
        response = await client.get(path)
        assert response.status_code == 401
        assert response.json()["error"]["code"] == "not_signed_in"


async def test_register_login_and_logout(alice: AsyncClient) -> None:
    assert (await alice.get("/api/me")).json()["email"] == "alice@example.com"

    old_cookie = alice.cookies["affordly_session"]
    assert (await alice.post("/api/auth/logout")).status_code == 204
    alice.cookies.set("affordly_session", old_cookie)
    assert (await alice.get("/api/me")).status_code == 401


async def test_session_cookie_is_locked_down(client: AsyncClient, alice: AsyncClient) -> None:
    response = await client.post(
        "/api/auth/login", data={"username": "alice@example.com", "password": PASSWORD}
    )
    cookie = response.headers["set-cookie"].lower()
    assert "httponly" in cookie
    assert "samesite=lax" in cookie


async def test_database_holds_only_a_digest_of_the_session_token(
    alice: AsyncClient, db: AsyncSession
) -> None:
    stored = await db.scalar(select(AccessToken.token))
    assert stored != alice.cookies["affordly_session"]
    assert len(stored or "") == 64


async def test_old_sessions_expire(alice: AsyncClient, db: AsyncSession) -> None:
    await db.execute(update(AccessToken).values(created_at=datetime.now(UTC) - timedelta(days=15)))
    await db.commit()
    assert (await alice.get("/api/me")).status_code == 401


async def test_clean_up_removes_old_sessions_and_keeps_current_ones(
    alice: AsyncClient, bob: AsyncClient, db: AsyncSession
) -> None:
    oldest = await db.scalar(select(AccessToken.token).limit(1))
    await db.execute(
        update(AccessToken)
        .where(AccessToken.token == oldest)
        .values(created_at=datetime.now(UTC) - timedelta(days=15))
    )
    await db.commit()
    await delete_expired(db, datetime.now(UTC), session_days=14)
    assert await db.scalar(select(func.count()).select_from(AccessToken)) == 1
    assert await db.scalar(select(func.count()).select_from(User)) == 2


async def test_field_errors_are_in_plain_words(alice: AsyncClient) -> None:
    response = await alice.post("/api/affordability", json={"item": "a\u0007b", "price_cents": -1})
    fields = response.json()["error"]["fields"]
    assert fields == {"item": "Check this one.", "price_cents": "Enter a bigger number."}


async def test_weak_password_is_refused_with_a_reason(client: AsyncClient) -> None:
    response = await client.post(
        "/api/auth/register", json={"email": "c@example.com", "password": "short"}
    )
    assert response.status_code == 422
    assert "10 characters" in response.json()["error"]["fields"]["password"]


async def test_registering_cannot_grant_extra_powers(client: AsyncClient, db: AsyncSession) -> None:
    await client.post(
        "/api/auth/register",
        json={
            "email": "mallory@example.com",
            "password": PASSWORD,
            "is_superuser": True,
            "is_demo": True,
        },
    )
    user = await db.scalar(select(User).where(User.email == "mallory@example.com"))
    assert user is not None
    assert not user.is_superuser
    assert not user.is_demo


async def test_wrong_password_and_unknown_email_look_the_same(
    alice: AsyncClient, client: AsyncClient
) -> None:
    wrong = await client.post(
        "/api/auth/login", data={"username": "alice@example.com", "password": "not the password"}
    )
    unknown = await client.post(
        "/api/auth/login", data={"username": "nobody@example.com", "password": "not the password"}
    )
    assert wrong.status_code == unknown.status_code == 400
    assert wrong.json() == unknown.json()


async def test_impossible_emails_are_refused_like_any_wrong_login(client: AsyncClient) -> None:
    for email in ("a\x00@example.com", "a" * 400 + "@example.com"):
        response = await client.post("/api/auth/login", data={"username": email, "password": "x"})
        assert response.status_code == 400
        assert response.json()["error"]["message"] == "That email and password do not match."


async def test_writes_from_another_site_are_blocked(alice: AsyncClient) -> None:
    evil = await alice.post("/api/auth/logout", headers={"Origin": "https://evil.example"})
    assert evil.status_code == 403
    fetch_metadata = await alice.post("/api/auth/logout", headers={"Sec-Fetch-Site": "cross-site"})
    assert fetch_metadata.status_code == 403
    assert (await alice.get("/api/me")).status_code == 200


async def test_responses_are_not_cached_and_carry_security_headers(client: AsyncClient) -> None:
    response = await client.get("/api/health")
    assert response.headers["cache-control"] == "no-store"
    assert response.headers["x-content-type-options"] == "nosniff"
    assert "frame-ancestors 'none'" in response.headers["content-security-policy"]


async def test_oversized_bodies_are_refused(client: AsyncClient) -> None:
    response = await client.post("/api/demo", content=b"x" * (6 * 1024 * 1024))
    assert response.status_code == 413


async def test_validation_errors_never_echo_what_was_sent(client: AsyncClient) -> None:
    response = await client.post("/api/demo", json={"time_zone": "4111-secret-value"})
    assert response.status_code == 422
    assert "4111" not in response.text
    assert response.json()["error"]["fields"] == {"time_zone": "Unknown time zone."}


async def test_demo_starts_with_data_and_no_signup(client: AsyncClient) -> None:
    assert (await client.post("/api/demo", json={})).status_code == 204
    assert (await client.get("/api/me")).json()["is_demo"] is True
    assert (await client.get("/api/transactions")).json()["total"] > 200


async def test_expired_demos_are_removed_with_all_their_data(
    new_client: NewClient, alice: AsyncClient, db: AsyncSession
) -> None:
    first = new_client()
    await first.post("/api/demo", json={})
    first_user = await db.scalar(select(User.id).where(User.is_demo))
    await db.execute(
        update(User).where(User.is_demo).values(expires_at=datetime.now(UTC) - timedelta(hours=1))
    )
    await db.commit()

    await delete_expired(db, datetime.now(UTC), session_days=14)
    left = await db.scalar(
        select(func.count()).select_from(Transaction).where(Transaction.user_id == first_user)
    )
    assert left == 0
    assert (await first.get("/api/me")).status_code == 401
    assert (await alice.get("/api/me")).status_code == 200
