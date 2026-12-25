from collections.abc import Sequence

from pydantic import BaseModel, ConfigDict

from affordly.domain.facts import Fact, FactKind, Segment


class FactRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    kind: FactKind
    value: int | str


class SegmentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    text: str | None
    fact: str | None


class ExplanationRead(BaseModel):
    """Text with gaps. The app fills each gap with the computed fact it names."""

    segments: list[SegmentRead]
    facts: list[FactRead]


class AiExplanationRead(BaseModel):
    explanation: ExplanationRead
    by_ai: bool
    """False when the AI failed and the built-in wording is shown instead."""


def explanation_read(segments: Sequence[Segment], facts: Sequence[Fact]) -> ExplanationRead:
    used = {segment.fact for segment in segments}
    return ExplanationRead(
        segments=[SegmentRead.model_validate(segment) for segment in segments],
        facts=[FactRead.model_validate(fact) for fact in facts if fact.id in used],
    )
