"""A predictable stand-in, so tests and local work need no key and cost nothing."""

from collections.abc import Sequence

from affordly.ai.assistant import Draft, ExplainRequest
from affordly.domain.categories import Category


class FakeAssistant:
    async def explain(self, request: ExplainRequest) -> Draft:
        first, second = request.facts[0], request.facts[1]
        return Draft(
            verdict=request.verdict,
            text=(
                f"Think of it this way. The {first.meaning} is {{{first.id}}},"
                f" and the {second.meaning} is {{{second.id}}}."
            ),
        )

    async def sort_merchants(self, merchants: Sequence[str]) -> dict[int, str]:
        return {index: Category.SHOPPING for index, _ in enumerate(merchants)}
