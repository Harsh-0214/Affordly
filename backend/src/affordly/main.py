import asyncio
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime

from fastapi import APIRouter, FastAPI
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import async_sessionmaker

from affordly.api import (
    accounts,
    affordability,
    ask,
    budget,
    categories,
    challenges,
    goals,
    health,
    house,
    insights,
    investments,
    learn,
    me,
    pay,
    payments,
    profile,
    quick_add,
    refunds,
    rules,
    session,
    subscriptions,
    transactions,
    transfers,
    upcoming,
    wishes,
    worth,
)
from affordly.config import get_settings
from affordly.db import get_engine
from affordly.errors import install_error_handlers
from affordly.middleware import RequestGuardMiddleware
from affordly.services.demo import delete_expired

logger = logging.getLogger("affordly")


CLEANUP_EVERY_SECONDS = 3600


async def _clean_up_regularly() -> None:
    while True:
        try:
            async with async_sessionmaker(get_engine())() as session:
                await delete_expired(session, datetime.now(UTC), get_settings().session_days)
        except (SQLAlchemyError, OSError) as exc:
            logger.warning("Clean-up failed and will be tried again: %s", type(exc).__name__)
        await asyncio.sleep(CLEANUP_EVERY_SECONDS)


@asynccontextmanager
async def _lifespan(_: FastAPI) -> AsyncIterator[None]:
    cleanup = asyncio.create_task(_clean_up_regularly())
    yield
    cleanup.cancel()


def create_app() -> FastAPI:
    settings = get_settings()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    docs = settings.environment != "production"
    app = FastAPI(
        title="Affordly API",
        openapi_url="/api/openapi.json" if docs else None,
        docs_url=None,
        redoc_url=None,
        lifespan=_lifespan,
    )
    api = APIRouter(prefix="/api")
    for module in (
        health,
        session,
        me,
        profile,
        accounts,
        investments,
        pay,
        payments,
        transactions,
        quick_add,
        refunds,
        subscriptions,
        transfers,
        rules,
        categories,
        insights,
        upcoming,
        wishes,
        worth,
        budget,
        goals,
        challenges,
        affordability,
        ask,
        house,
        learn,
    ):
        api.include_router(module.router)
    app.include_router(api)
    install_error_handlers(app)
    app.add_middleware(RequestGuardMiddleware, app_origin=settings.app_origin)
    return app
