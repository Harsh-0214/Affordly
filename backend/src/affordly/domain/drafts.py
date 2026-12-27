"""Checks on AI output. Anything that could carry a figure the app did not compute is refused."""

import re
import unicodedata
from collections.abc import Mapping, Sequence

from affordly.domain.categories import NOT_SPENDING, Category
from affordly.domain.facts import Fact, Segment, to_segments

MAX_DRAFT_CHARS = 700

_NUMBER_WORDS = re.compile(
    r"\b(zero|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|"
    r"fifteen|sixteen|seventeen|eighteen|nineteen|twenty|thirty|forty|fifty|sixty|seventy|"
    r"eighty|ninety|hundreds?|thousands?|millions?|billions?|dozens?|half|halves|quarters?|"
    r"thirds?|twice|thrice|doubles?|doubled|triples?|tripled|percent|percentage|dollars?|"
    r"cents?|bucks?|grand|couple|fortnight|january|february|march|april|may|june|july|"
    r"august|september|october|november|december)\b",
    re.IGNORECASE,
)
_MAY_AS_VERB = re.compile(r"\bmay(?= [a-z])")
LINK = re.compile(r"://|www\.|\S@\S|\.(com|ca|net|org|io)\b", re.IGNORECASE)
_MARKUP = set("<>{}[]|`*_\\%")


class DraftRejected(Exception):
    """The message says why, without repeating what the AI wrote."""


def check_draft(
    text: str, verdict: str, facts: Sequence[Fact], expected_verdict: str
) -> list[Segment]:
    """Turn an AI draft into segments, or refuse it."""
    if verdict != expected_verdict:
        raise DraftRejected("different verdict")
    if len(text) > MAX_DRAFT_CHARS:
        raise DraftRejected("too long")
    try:
        segments = to_segments(text.strip(), facts)
    except ValueError as exc:
        raise DraftRejected("unknown fact") from exc
    if not any(segment.fact for segment in segments):
        raise DraftRejected("no facts used")
    for segment in segments:
        if segment.text is not None:
            _check_words(segment.text)
    return segments


def _check_words(text: str) -> None:
    for character in text:
        kind = unicodedata.category(character)
        if kind.startswith("N") or character.isnumeric():
            raise DraftRejected("number")
        if kind == "Sc" or character in _MARKUP or kind.startswith("C"):
            raise DraftRejected("symbol")
    plain = unicodedata.normalize("NFKC", text)
    if _NUMBER_WORDS.search(_MAY_AS_VERB.sub("", plain)):
        raise DraftRejected("number word")
    if LINK.search(plain):
        raise DraftRejected("link")


def check_choices(choices: Mapping[int, str], count: int) -> dict[int, Category]:
    """Keep answers about merchants we asked about, in categories that hold spending.

    Bank fees are left to the built-in words. A guess there once turned card payments into fees.
    """
    refused = NOT_SPENDING | {Category.UNCATEGORIZED, Category.FEES}
    allowed = {str(c): c for c in Category if c not in refused}
    return {
        index: allowed[choice]
        for index, choice in choices.items()
        if 0 <= index < count and choice in allowed
    }
