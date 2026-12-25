"""Access to the AI: configured by the server, switched on by the person, and rate limited."""

from functools import lru_cache
from typing import Annotated

from fastapi import Depends
from limits import parse

from affordly.ai.anthropic_assistant import AnthropicAssistant
from affordly.ai.assistant import Assistant
from affordly.ai.fake import FakeAssistant
from affordly.auth import CurrentUser
from affordly.config import get_settings
from affordly.errors import AppError
from affordly.rate_limit import check_limit

PER_PERSON = parse("30 per hour")


@lru_cache
def configured_assistant() -> Assistant | None:
    settings = get_settings()
    if settings.ai_mode == "fake":
        return FakeAssistant()
    if settings.anthropic_api_key and settings.anthropic_model:
        return AnthropicAssistant(
            settings.anthropic_api_key.get_secret_value(), settings.anthropic_model
        )
    return None


type MaybeAssistant = Annotated[Assistant | None, Depends(configured_assistant)]


async def allowed_assistant(user: CurrentUser, assistant: MaybeAssistant) -> Assistant:
    if assistant is None:
        raise AppError(409, "ai_not_set_up", "The AI helper is not set up on this server.")
    if not user.ai_enabled:
        raise AppError(409, "ai_off", "Turn on the AI helper in Settings first.")
    await check_limit(PER_PERSON, "ai-person", str(user.id))
    await check_limit(parse(f"{get_settings().ai_daily_limit} per day"), "ai-server", "all")
    return assistant


type AllowedAssistant = Annotated[Assistant, Depends(allowed_assistant)]
