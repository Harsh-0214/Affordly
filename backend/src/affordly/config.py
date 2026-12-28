from functools import lru_cache
from typing import Literal

from pydantic import PostgresDsn, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=None, extra="ignore")

    environment: Literal["development", "test", "production"] = "development"
    database_url: PostgresDsn
    app_origin: str = "http://localhost:3000"
    cookie_secure: bool = True
    session_days: int = 14
    demo_hours: int = 24
    rate_limits_enabled: bool = True
    trusted_proxy_hops: int = 0
    """How many proxies in front of the website add to X-Forwarded-For. With 0 the header is
    ignored, because anyone can send a made-up one."""

    price_mode: Literal["live", "fake", "off"] = "live"

    ai_mode: Literal["anthropic", "fake"] = "anthropic"
    anthropic_api_key: SecretStr | None = None
    anthropic_model: str | None = None
    ai_daily_limit: int = 500
    agent_daily_limit: int = 200
    """Questions to Ask Affordly for the whole server. Each one is several AI requests."""

    @model_validator(mode="after")
    def production_must_be_locked_down(self) -> "Settings":
        if self.environment == "production":
            if not self.cookie_secure:
                raise ValueError("COOKIE_SECURE must be true in production")
            if self.ai_mode == "fake":
                raise ValueError("AI_MODE=fake is only for development and tests")
            if self.price_mode == "fake":
                raise ValueError("PRICE_MODE=fake is only for development and tests")
            if not self.rate_limits_enabled:
                raise ValueError("RATE_LIMITS_ENABLED must be true in production")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
