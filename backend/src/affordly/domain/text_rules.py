"""Rules a person writes, such as: anything that says "paydirect" is gambling."""

import unicodedata
from collections.abc import Sequence
from dataclasses import dataclass
from functools import cached_property


def fold(text: str) -> str:
    """Lower case, without accents or extra spaces, so "Métro" and "METRO" are the same."""
    if not text.isascii():
        text = "".join(
            ch for ch in unicodedata.normalize("NFKD", text) if not unicodedata.combining(ch)
        )
    return " ".join(text.casefold().split())


@dataclass(frozen=True)
class TextRule:
    text: str
    category: str
    except_text: str | None = None

    @cached_property
    def wanted(self) -> str:
        return fold(self.text)

    @cached_property
    def unwanted(self) -> str:
        return fold(self.except_text or "")


def find_rule(description: str, rules: Sequence[TextRule]) -> TextRule | None:
    """The rule that decides a row. The longest text wins, then the one that comes first."""
    if not rules:
        return None
    said = fold(description)
    fitting = [
        rule
        for rule in rules
        if rule.wanted and rule.wanted in said and not (rule.unwanted and rule.unwanted in said)
    ]
    return max(fitting, key=lambda rule: len(rule.wanted), default=None)


def match_text(description: str, rules: Sequence[TextRule]) -> str | None:
    """The category of the rule that fits, or None. Newer rules come first in the list."""
    rule = find_rule(description, rules)
    return rule.category if rule else None
