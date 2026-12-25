"""Money is always integer cents. Decimal is used only between parsing and rounding."""

import re
from decimal import ROUND_CEILING, ROUND_HALF_UP, Decimal, InvalidOperation

MAX_CENTS = 100_000_000_000

_JUNK = re.compile(r"(CAD|C\$|\$|\s|\u00a0|\u202f)", re.IGNORECASE)
_THOUSANDS_COMMA = re.compile(r"^\d{1,3}(,\d{3})+(\.\d+)?$")
_DECIMAL_COMMA = re.compile(r"^\d+,\d{1,2}$")
_PLAIN = re.compile(r"^(\d+(\.\d*)?|\.\d+)$")


def round_cents(value: Decimal) -> int:
    return int(value.quantize(Decimal(1), rounding=ROUND_HALF_UP))


def ceil_div(numerator: int, denominator: int) -> int:
    if denominator <= 0:
        raise ValueError("denominator must be positive")
    return -(-numerator // denominator)


def ceil_cents(value: Decimal) -> int:
    return int(value.to_integral_value(rounding=ROUND_CEILING))


def parse_amount(text: str) -> int:
    """Turn bank text such as "$1,234.56", "(12.00)", "12.00-" or "1 234,56" into cents."""
    raw = _JUNK.sub("", text).replace("\u2212", "-")
    negative = False
    if raw.startswith("(") and raw.endswith(")"):
        negative, raw = True, raw[1:-1]
    suffix = raw[-2:].upper()
    if suffix in {"CR", "DR"}:
        negative, raw = negative or suffix == "DR", raw[:-2]
    if raw.endswith("-"):
        negative, raw = True, raw[:-1]
    if raw.startswith(("-", "+")):
        negative, raw = negative or raw[0] == "-", raw[1:]

    if _THOUSANDS_COMMA.match(raw):
        raw = raw.replace(",", "")
    elif _DECIMAL_COMMA.match(raw):
        raw = raw.replace(",", ".")
    if not _PLAIN.match(raw) or not raw.isascii():
        raise ValueError("not an amount")
    try:
        cents = round_cents(Decimal(raw) * 100)
    except InvalidOperation as exc:
        raise ValueError("amount is too large") from exc
    if cents > MAX_CENTS:
        raise ValueError("amount is too large")
    return -cents if negative else cents


def format_cents(cents: int) -> str:
    sign = "-" if cents < 0 else ""
    dollars, rest = divmod(abs(cents), 100)
    return f"{sign}${dollars:,}.{rest:02d}"


def decimal_text(cents: int) -> str:
    sign = "-" if cents < 0 else ""
    dollars, rest = divmod(abs(cents), 100)
    return f"{sign}{dollars}.{rest:02d}"
