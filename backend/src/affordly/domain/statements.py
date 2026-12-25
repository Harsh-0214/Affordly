"""Read bank CSV text. Everything in the file is untrusted input."""

import csv
import hashlib
import io
import re
import unicodedata
from collections import Counter
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import date, datetime, timedelta

from affordly.domain.money import parse_amount

MAX_CHARS = 2_000_000
MAX_ROWS = 20_000
MAX_COLUMNS = 40
MAX_DESCRIPTION = 200
SAMPLE_ROWS = 5
EARLIEST = date(1990, 1, 1)
# Banks sometimes date a pending purchase a few days ahead. Anything later is a mistake.
DAYS_AHEAD_ALLOWED = 7

DATE_FORMATS = {
    "%Y-%m-%d": "2026-03-04 (year, month, day)",
    "%Y/%m/%d": "2026/03/04 (year, month, day)",
    "%Y%m%d": "20260304 (year, month, day)",
    "%m/%d/%Y": "03/04/2026 (month, day, year)",
    "%d/%m/%Y": "04/03/2026 (day, month, year)",
    "%m-%d-%Y": "03-04-2026 (month, day, year)",
    "%d-%m-%Y": "04-03-2026 (day, month, year)",
    "%m/%d/%y": "03/04/26 (month, day, year)",
    "%d/%m/%y": "04/03/26 (day, month, year)",
    "%d %b %Y": "04 Mar 2026",
    "%d-%b-%Y": "04-Mar-2026",
    "%b %d, %Y": "Mar 4, 2026",
    "%B %d, %Y": "March 4, 2026",
}

_DATE_NAMES = ("transaction date", "trans date", "posted date", "posting date", "date")
_DESCRIPTION_NAMES = (
    "description 1",
    "description",
    "merchant",
    "payee",
    "details",
    "memo",
    "name",
)
_AMOUNT_NAMES = ("cad$", "amount", "transaction amount", "montant")
_OUT_NAMES = ("debit", "withdrawal", "withdrawals", "money out", "charge", "paid out")
_IN_NAMES = ("credit", "deposit", "deposits", "money in", "payment", "paid in")

# Seven or more digits, possibly spaced or dashed, are treated as an account or card number.
_LONG_NUMBER = re.compile(r"(?:[\dXx*][ -]?){6,}\d")


class StatementError(ValueError):
    """A problem with the file, worded for the person who uploaded it."""


@dataclass(frozen=True)
class ColumnMap:
    has_header: bool
    date_column: int
    description_column: int
    date_format: str
    amount_column: int | None = None
    out_column: int | None = None
    in_column: int | None = None
    positive_is_spending: bool = False

    def __post_init__(self) -> None:
        split = self.out_column is not None and self.in_column is not None
        if (self.amount_column is not None) == split:
            raise StatementError(
                "Pick one amount column, or both a money out and a money in column."
            )
        if self.date_format not in DATE_FORMATS:
            raise StatementError("Pick one of the listed date formats.")


@dataclass(frozen=True)
class StatementRow:
    posted_on: date
    description: str
    amount_cents: int


@dataclass(frozen=True)
class ParsedStatement:
    rows: list[StatementRow]
    skipped_lines: list[int]


@dataclass(frozen=True)
class Suggestion:
    columns: list[str]
    sample: list[list[str]]
    row_count: int
    has_header: bool
    date_column: int | None
    description_column: int | None
    amount_column: int | None
    out_column: int | None
    in_column: int | None
    positive_is_spending: bool
    date_formats: list[str]


def read_table(text: str) -> list[list[str]]:
    if len(text) > MAX_CHARS:
        raise StatementError("That file is too big. The limit is 2 MB.")
    if "\x00" in text or text.startswith(("PK\x03\x04", "%PDF")):
        raise StatementError("That is not a CSV file. Export your statement as CSV and try again.")
    text = text.removeprefix("\ufeff")
    delimiter = _guess_delimiter(text)
    table: list[list[str]] = []
    try:
        for row in csv.reader(io.StringIO(text), delimiter=delimiter):
            if any(cell.strip() for cell in row):
                table.append(row[:MAX_COLUMNS])
            if len(table) > MAX_ROWS:
                raise StatementError(f"That file has more than {MAX_ROWS:,} rows. Split it up.")
    except csv.Error as exc:
        raise StatementError("We could not read that file as CSV.") from exc
    if not table or max(len(row) for row in table) < 3:
        raise StatementError("We need at least a date, a description and an amount in each row.")
    return table


def _guess_delimiter(text: str) -> str:
    lines = [line for line in text[:8192].splitlines() if line.strip()][:5]
    return max(",;\t|", key=lambda d: min((line.count(d) for line in lines), default=0))


def clean_description(text: str) -> str:
    """Drop invisible characters and hide anything that looks like an account number."""
    visible = "".join(
        " " if unicodedata.category(ch)[0] in "CZ" else ch
        for ch in unicodedata.normalize("NFKC", text)
    )
    # Matching takes time that grows with the square of the length, so cut the text down first.
    tidy = " ".join(visible.split())[: MAX_DESCRIPTION * 3]
    return _LONG_NUMBER.sub("[number]", tidy)[:MAX_DESCRIPTION].strip()


def parse_date(text: str, date_format: str) -> date:
    day = datetime.strptime(text.strip(), date_format).date()  # noqa: DTZ007
    if day < EARLIEST:
        raise ValueError("date is too old")
    return day


def matching_date_formats(values: Sequence[str]) -> list[str]:
    """Every format that reads all the values. More than one means we must ask."""

    def fits(date_format: str) -> bool:
        try:
            return all(parse_date(value, date_format) for value in values)
        except ValueError:
            return False

    return [date_format for date_format in DATE_FORMATS if values and fits(date_format)]


def _is_date(text: str) -> bool:
    return bool(matching_date_formats([text]))


def _is_amount(text: str) -> bool:
    try:
        parse_amount(text)
    except ValueError:
        return False
    return True


def _cell(row: Sequence[str], index: int) -> str:
    return row[index].strip() if index < len(row) else ""


def _find(header: Sequence[str], names: Sequence[str]) -> int | None:
    for name in names:
        if name in header:
            return header.index(name)
    for name in names:
        for index, cell in enumerate(header):
            if re.search(rf"\b{re.escape(name)}\b", cell):
                return index
    return None


def suggest_mapping(table: list[list[str]]) -> Suggestion:
    width = max(len(row) for row in table)
    has_header = not any(_is_date(cell) for cell in table[0])
    body = table[1:] if has_header else table
    if not body:
        raise StatementError("That file has column names but no transactions.")
    header = [cell.strip().lower() for cell in table[0]] if has_header else []

    out_column = _find(header, _OUT_NAMES)
    in_column = _find(header, _IN_NAMES)
    amount_column = _find(header, _AMOUNT_NAMES)
    if out_column is None or in_column is None or out_column == in_column:
        out_column = in_column = None
    else:
        amount_column = None

    date_column = _find(header, _DATE_NAMES)
    if date_column is None:
        date_column = next((i for i in range(width) if _mostly(body, i, _is_date)), None)
    description_column = _find(header, _DESCRIPTION_NAMES)
    if description_column is None:
        description_column = _longest_text_column(body, width)

    if amount_column is None and out_column is None:
        numeric = [
            i
            for i in range(width)
            if i not in {date_column, description_column} and _is_money_column(body, i)
        ]
        if len(numeric) >= 2 and _never_both(body, numeric[0], numeric[1]):
            out_column, in_column = numeric[0], numeric[1]
        elif numeric:
            amount_column = numeric[0]

    dates = [_cell(row, date_column) for row in body] if date_column is not None else []
    columns = [
        (table[0][i].strip()[:40] if has_header and i < len(table[0]) else "") or f"Column {i + 1}"
        for i in range(width)
    ]
    return Suggestion(
        columns=columns,
        sample=[[_preview_cell(_cell(row, i)) for i in range(width)] for row in body[:SAMPLE_ROWS]],
        row_count=len(body),
        has_header=has_header,
        date_column=date_column,
        description_column=description_column,
        amount_column=amount_column,
        out_column=out_column,
        in_column=in_column,
        positive_is_spending=(amount_column is not None and _mostly_positive(body, amount_column)),
        date_formats=matching_date_formats([d for d in dates if d]) or _best_formats(dates),
    )


def _preview_cell(text: str) -> str:
    """A date such as 2026-03-04 would otherwise be hidden as if it were an account number."""
    return (text if _is_date(text) else clean_description(text))[:60]


def _mostly(body: list[list[str]], column: int, test: Callable[[str], bool]) -> bool:
    sample = body[:50]
    return sum(test(_cell(row, column)) for row in sample) * 10 > len(sample) * 9


def _is_money_column(body: list[list[str]], column: int) -> bool:
    values = [v for row in body[:50] if (v := _cell(row, column))]
    return bool(values) and all(_is_amount(v) for v in values)


def _never_both(body: list[list[str]], left: int, right: int) -> bool:
    return all(bool(_cell(row, left)) != bool(_cell(row, right)) for row in body[:50])


def _longest_text_column(body: list[list[str]], width: int) -> int | None:
    def letters(column: int) -> int:
        return sum(ch.isalpha() for row in body[:50] for ch in _cell(row, column))

    best = max(range(width), key=letters)
    return best if letters(best) else None


def _mostly_positive(body: list[list[str]], column: int) -> bool:
    amounts = [parse_amount(v) for row in body if _is_amount(v := _cell(row, column))]
    return sum(a > 0 for a in amounts) > len(amounts) / 2


def _best_formats(dates: Sequence[str]) -> list[str]:
    """A stray footer line can break a perfect match, so accept what fits most rows."""
    counts = Counter(f for day in dates[:50] for f in matching_date_formats([day]))
    top = max(counts.values(), default=0)
    return [date_format for date_format in DATE_FORMATS if top and counts[date_format] == top]


def parse_statement(table: list[list[str]], mapping: ColumnMap, today: date) -> ParsedStatement:
    """Rows that cannot be read are reported by line number, never guessed."""
    rows: list[StatementRow] = []
    skipped: list[int] = []
    first_line = 2 if mapping.has_header else 1
    for line, raw in enumerate(table[1:] if mapping.has_header else table, start=first_line):
        try:
            row = _parse_row(raw, mapping)
        except ValueError:
            skipped.append(line)
            continue
        if row.posted_on > today + timedelta(days=DAYS_AHEAD_ALLOWED):
            skipped.append(line)
        else:
            rows.append(row)
    return ParsedStatement(rows, skipped)


def _parse_row(raw: Sequence[str], mapping: ColumnMap) -> StatementRow:
    description = clean_description(_cell(raw, mapping.description_column))
    if not description:
        raise ValueError("missing description")
    if mapping.amount_column is not None:
        amount = parse_amount(_cell(raw, mapping.amount_column))
        if mapping.positive_is_spending:
            amount = -amount
    else:
        assert mapping.out_column is not None and mapping.in_column is not None  # noqa: S101
        out_text, in_text = _cell(raw, mapping.out_column), _cell(raw, mapping.in_column)
        if not out_text and not in_text:
            raise ValueError("missing amount")
        amount = abs(parse_amount(in_text)) if in_text else 0
        amount -= abs(parse_amount(out_text)) if out_text else 0
    if amount == 0:
        raise ValueError("zero amount")
    return StatementRow(
        parse_date(_cell(raw, mapping.date_column), mapping.date_format), description, amount
    )


def fingerprints(account_id: str, rows: Sequence[StatementRow]) -> list[str]:
    """Identify each row so a second import can skip it.

    Identical rows in one file get different numbers, so two equal coffees on one day both count.
    """
    seen: Counter[StatementRow] = Counter()
    result = []
    for row in rows:
        seen[row] += 1
        identity = "\x1f".join(
            (
                account_id,
                row.posted_on.isoformat(),
                str(row.amount_cents),
                row.description.upper(),
                str(seen[row]),
            )
        )
        result.append(hashlib.sha256(identity.encode()).hexdigest())
    return result
