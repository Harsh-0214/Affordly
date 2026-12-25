"""What the app needs from an AI, whoever provides it."""

from collections.abc import Sequence
from dataclasses import dataclass
from enum import StrEnum
from typing import Protocol

from affordly.domain.facts import Fact


class Topic(StrEnum):
    AFFORDABILITY = "affordability"
    HOUSE = "house"


@dataclass(frozen=True)
class ExplainRequest:
    topic: Topic
    verdict: str
    facts: Sequence[Fact]


@dataclass(frozen=True)
class Draft:
    """Unchecked output. It must pass affordly.domain.drafts before anyone sees it."""

    verdict: str
    text: str


class AssistantFailed(Exception):
    """The AI gave no usable answer. The message holds no user data."""


class Assistant(Protocol):
    async def explain(self, request: ExplainRequest) -> Draft: ...

    async def sort_merchants(self, merchants: Sequence[str]) -> dict[int, str]:
        """Map each merchant's position to a category name."""
        ...
