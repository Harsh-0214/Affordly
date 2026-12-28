import os

TEST_DATABASE_URL = os.environ.get(
    "TEST_DATABASE_URL", "postgresql+asyncpg://affordly:affordly@localhost:5432/affordly_test"
)
os.environ.update(
    ENVIRONMENT="test",
    DATABASE_URL=TEST_DATABASE_URL,
    COOKIE_SECURE="false",
    RATE_LIMITS_ENABLED="false",
    APP_ORIGIN="http://test",
    AI_MODE="anthropic",
    PRICE_MODE="fake",
)
os.environ.pop("ANTHROPIC_API_KEY", None)
os.environ.pop("ANTHROPIC_MODEL", None)
