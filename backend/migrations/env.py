import asyncio
from typing import Literal

from alembic import context
from fastapi_users_db_sqlalchemy.generics import GUID, TIMESTAMPAware
from sqlalchemy import Connection

from affordly.db import get_engine
from affordly.models import Base


def plain_types(kind: str, value: object, _: object) -> str | Literal[False]:
    """Keep migrations free of imports from the auth library."""
    if kind == "type" and isinstance(value, GUID):
        return "sa.Uuid()"
    if kind == "type" and isinstance(value, TIMESTAMPAware):
        return "sa.DateTime(timezone=True)"
    return False


def run(connection: Connection) -> None:
    context.configure(
        connection=connection,
        target_metadata=Base.metadata,
        render_item=plain_types,
    )
    with context.begin_transaction():
        context.run_migrations()


async def main() -> None:
    async with get_engine().connect() as connection:
        await connection.run_sync(run)
        await connection.commit()
    await get_engine().dispose()


asyncio.run(main())
