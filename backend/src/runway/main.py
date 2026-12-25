import logging

from fastapi import APIRouter, FastAPI

from runway.api import (
    affordability,
    budget,
    goals,
    health,
    house,
    insights,
    me,
    profile,
    session,
    transactions,
)
from runway.config import get_settings
from runway.errors import install_error_handlers
from runway.middleware import RequestGuardMiddleware


def create_app() -> FastAPI:
    settings = get_settings()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    docs = settings.environment != "production"
    app = FastAPI(
        title="Runway API",
        openapi_url="/api/openapi.json" if docs else None,
        docs_url=None,
        redoc_url=None,
    )
    api = APIRouter(prefix="/api")
    for module in (
        health,
        session,
        me,
        profile,
        transactions,
        insights,
        budget,
        goals,
        affordability,
        house,
    ):
        api.include_router(module.router)
    app.include_router(api)
    install_error_handlers(app)
    app.add_middleware(RequestGuardMiddleware, app_origin=settings.app_origin)
    return app
