import subprocess
import sys
from collections.abc import AsyncIterator, Awaitable, Callable
from pathlib import Path

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from affordly.db import get_engine
from affordly.main import create_app
from affordly.models import Base

BACKEND = Path(__file__).parents[2]
PASSWORD = "correct horse battery"

type NewClient = Callable[[], AsyncClient]
type SignUp = Callable[[str], Awaitable[AsyncClient]]


@pytest.fixture(scope="session", autouse=True)
def migrated_database() -> None:
    for command in (["downgrade", "base"], ["upgrade", "head"]):
        subprocess.run(  # noqa: S603
            [sys.executable, "-m", "alembic", *command], cwd=BACKEND, check=True
        )


@pytest.fixture(autouse=True)
async def empty_tables(migrated_database: None) -> None:
    tables = ", ".join(f'"{table.name}"' for table in Base.metadata.sorted_tables)
    async with get_engine().begin() as connection:
        await connection.execute(text(f"TRUNCATE {tables} CASCADE"))


@pytest.fixture
async def db() -> AsyncIterator[AsyncSession]:
    async with AsyncSession(get_engine(), expire_on_commit=False) as session:
        yield session


@pytest.fixture
async def new_client() -> AsyncIterator[NewClient]:
    app = create_app()
    opened: list[AsyncClient] = []

    def open_client() -> AsyncClient:
        client = AsyncClient(
            transport=ASGITransport(app=app, raise_app_exceptions=False), base_url="http://test"
        )
        opened.append(client)
        return client

    yield open_client
    for client in opened:
        await client.aclose()


@pytest.fixture
def client(new_client: NewClient) -> AsyncClient:
    return new_client()


@pytest.fixture
def sign_up(new_client: NewClient) -> SignUp:
    async def make(email: str) -> AsyncClient:
        client = new_client()
        created = await client.post(
            "/api/auth/register", json={"email": email, "password": PASSWORD}
        )
        assert created.status_code == 201, created.text
        logged_in = await client.post(
            "/api/auth/login", data={"username": email, "password": PASSWORD}
        )
        assert logged_in.status_code == 204, logged_in.text
        return client

    return make


@pytest.fixture
async def alice(sign_up: SignUp) -> AsyncClient:
    return await sign_up("alice@example.com")


@pytest.fixture
async def bob(sign_up: SignUp) -> AsyncClient:
    return await sign_up("bob@example.com")
