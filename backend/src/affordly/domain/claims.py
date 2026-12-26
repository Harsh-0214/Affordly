"""Finds every figure and date in a piece of text, and checks each against what we know.

It would rather refuse a harmless answer than let a made-up figure through.
"""

import re
import unicodedata
from calendar import month_name
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from enum import StrEnum

from affordly.domain.facts import Fact, FactKind
from affordly.domain.money import round_cents


class ClaimKind(StrEnum):
    MONEY = "money"
    DATE = "date"
    MONTHS = "months"
    DAYS = "days"
    NUMBER = "number"


@dataclass(frozen=True)
class Claim:
    """`value` is cents, a count, or (year, month, day) with 0 for a part that was not said."""

    kind: ClaimKind
    value: int | tuple[int, int, int] | str
    text: str


_WORDS = {
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8,
    "nine": 9, "ten": 10, "eleven": 11, "twelve": 12,
}  # fmt: skip
_SCALE = {"k": 1_000, "thousand": 1_000, "grand": 1_000, "m": 1_000_000, "million": 1_000_000}
_MONTHS = {name.lower(): number for number, name in enumerate(month_name) if name} | {
    name[:3].lower(): number for number, name in enumerate(month_name) if name
}
_NUMBER = r"\d+(?:,\d{3})*(?:\.\d+)?"
_SMALL = "|".join(_WORDS)
_MONTH = (
    r"(?P<month>(?i:january|february|april|june|july|august|september|october|november|december"
    r"|jan|feb|apr|jun|jul|aug|sept?|oct|nov|dec)|March|Mar|May|MARCH|MAY)\b\.?"
)
_YEAR = r"(?P<year>(?:19|20)\d\d)"


def _cents(match: re.Match[str]) -> int:
    scale = _SCALE.get((match["scale"] or "").lower(), 1)
    return round_cents(Decimal(match["amount"].replace(",", "")) * scale * 100)


def _day(match: re.Match[str]) -> tuple[int, int, int]:
    parts = match.groupdict()
    month = parts["month"]
    number = int(month) if month.isdigit() else _MONTHS[month[:3].lower()]
    return int(parts.get("year") or 0), number, int(parts.get("day") or 0)


def _count(match: re.Match[str]) -> int:
    said = match["count"].lower()
    count = _WORDS.get(said) or int(said.replace(",", ""))
    return count * {"year": 12, "week": 7}.get(match["unit"].lower(), 1)


type _Read = Callable[[re.Match[str]], int | tuple[int, int, int] | str]

# Tried in this order. Text that one pattern has read is not read again.
_PATTERNS: tuple[tuple[ClaimKind, re.Pattern[str], _Read], ...] = (
    (
        ClaimKind.MONEY,
        re.compile(
            rf"(?:(?:CAD|CA|C)\s?)?\$\s?(?P<amount>{_NUMBER})"
            r"(?:\s?(?P<scale>k|m|thousand|grand|million)\b)?"
            rf"|\bCAD\s?(?P<amount2>{_NUMBER})",
            re.IGNORECASE,
        ),
        lambda m: (
            _cents(m) if m["amount"] else round_cents(Decimal(m["amount2"].replace(",", "")) * 100)
        ),
    ),
    (
        ClaimKind.MONEY,
        re.compile(
            rf"(?<![\w.])(?P<amount>{_NUMBER})\s?(?:(?P<scale>k|thousand|grand|million)\b"
            r"(?:\s(?:dollars?|bucks|CAD))?|(?:dollars?|bucks|CAD)\b)",
            re.IGNORECASE,
        ),
        _cents,
    ),
    (
        ClaimKind.DATE,
        re.compile(rf"\b{_YEAR}-(?P<month>0[1-9]|1[0-2])-(?P<day>[0-3]\d)\b"),
        _day,
    ),
    (
        ClaimKind.DATE,
        re.compile(rf"\b{_MONTH}\s(?P<day>[0-3]?\d)(?:st|nd|rd|th)?\b(?:,?\s{_YEAR}\b)?"),
        _day,
    ),
    (
        ClaimKind.DATE,
        re.compile(rf"\b(?P<day>[0-3]?\d)(?:st|nd|rd|th)?\s(?:of\s)?{_MONTH}(?:,?\s{_YEAR}\b)?"),
        _day,
    ),
    (ClaimKind.DATE, re.compile(rf"\b{_MONTH}(?:,?\s{_YEAR}\b)?"), _day),
    (
        ClaimKind.MONTHS,
        re.compile(
            rf"\b(?P<count>{_SMALL}|\d+)[\s-](?:more\s|full\s)?(?P<unit>month|year)s?\b", re.I
        ),
        _count,
    ),
    (
        ClaimKind.DAYS,
        re.compile(rf"\b(?P<count>{_SMALL}|\d+)[\s-](?:more\s)?(?P<unit>day|week)s?\b", re.I),
        _count,
    ),
    # Amounts in words are refused unless the person used the same words.
    (
        ClaimKind.NUMBER,
        re.compile(
            rf"\b(?:(?:{_SMALL})\s(?:dollars?|bucks|percent)|(?:thir|four|fif|six|seven|eigh|nine)"
            r"teen|(?:twen|thir|for|fif|six|seven|eigh|nine)ty|hundreds?|thousands?|millions?"
            r"|billions?|grand|dozens?)\b",
            re.IGNORECASE,
        ),
        lambda m: m[0].lower(),
    ),
    # A digit inside a name, such as FIT4LESS, is not a figure.
    (
        ClaimKind.NUMBER,
        re.compile(rf"(?<![A-Za-z\d]){_NUMBER}%?"),
        lambda m: m[0].replace(",", ""),
    ),
)


def find_claims(text: str) -> list[Claim]:
    rest = unicodedata.normalize("NFKC", text)
    claims = []
    for kind, pattern, read in _PATTERNS:
        for match in pattern.finditer(rest):
            claims.append(Claim(kind, read(match), match[0].strip(" .")))
        # A mark, not a space, so the words on each side cannot join into something new.
        rest = pattern.sub("\x00", rest)
    claims += [
        Claim(ClaimKind.NUMBER, character, character)
        for character in rest
        if (character.isnumeric() and not character.isascii())
        or (unicodedata.category(character) == "Sc" and character != "$")
    ]
    return claims


def _backs(fact: Fact, claim: Claim) -> bool:
    if fact.kind is FactKind.DATE:
        day = date.fromisoformat(str(fact.value))
        if claim.kind is ClaimKind.DATE and isinstance(claim.value, tuple):
            known = (day.year, day.month, day.day)
            return all(said in (0, real) for said, real in zip(claim.value, known, strict=True))
        return claim.kind is ClaimKind.NUMBER and claim.value == str(day.year)
    kinds = {
        FactKind.MONEY: ClaimKind.MONEY,
        FactKind.MONTHS: ClaimKind.MONTHS,
        FactKind.DAYS: ClaimKind.DAYS,
    }
    if fact.kind in kinds:
        return claim.kind is kinds[fact.kind] and claim.value == abs(int(fact.value))
    return (
        fact.kind is FactKind.COUNT
        and claim.kind is ClaimKind.NUMBER
        and claim.value == str(fact.value)
    )


def _said(question: Iterable[Claim]) -> set[tuple[ClaimKind, object]]:
    said: set[tuple[ClaimKind, object]] = set()
    for claim in question:
        said.add((claim.kind, claim.value))
        if claim.kind is ClaimKind.NUMBER and re.fullmatch(_NUMBER, str(claim.value)):
            # "AirPods for 249" means dollars, even without the sign.
            said.add((ClaimKind.MONEY, round_cents(Decimal(str(claim.value)) * 100)))
    return said


def unsupported(text: str, facts: Sequence[Fact], question: str) -> list[str]:
    """The figures and dates in the text that are in neither the facts nor the question."""
    said = _said(find_claims(question))
    return [
        claim.text
        for claim in find_claims(text)
        if (claim.kind, claim.value) not in said and not any(_backs(f, claim) for f in facts)
    ]


def is_used(fact: Fact, text: str) -> bool:
    return any(_backs(fact, claim) for claim in find_claims(text))


def amounts_in(text: str) -> set[int]:
    """Every number a person may have meant as a price, in cents."""
    return {int(str(value)) for kind, value in _said(find_claims(text)) if kind is ClaimKind.MONEY}
