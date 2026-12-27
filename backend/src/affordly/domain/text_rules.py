"""Rules a person writes, such as: anything that says "paydirect" is gambling."""

from collections.abc import Sequence
from dataclasses import dataclass


@dataclass(frozen=True)
class TextRule:
    text: str
    category: str
    except_text: str | None = None


def match_text(description: str, rules: Sequence[TextRule]) -> str | None:
    """The category of the rule that fits, or None. Newer rules come first in the list."""
    return None
