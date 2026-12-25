"""Turns transactions into a CSV that is safe to open in a spreadsheet."""

import csv
import io
from collections.abc import Iterable, Sequence


def safe_cell(text: str) -> str:
    """A leading quote stops spreadsheets from running statement text as a formula."""
    risky = text.startswith(("\t", "\r")) or text.lstrip().startswith(("=", "+", "-", "@"))
    return f"'{text}" if risky else text


def plain_amount(cents: int) -> str:
    sign = "-" if cents < 0 else ""
    dollars, rest = divmod(abs(cents), 100)
    return f"{sign}{dollars}.{rest:02d}"


def to_csv(header: Sequence[str], rows: Iterable[Sequence[str]]) -> str:
    output = io.StringIO()
    writer = csv.writer(output, lineterminator="\r\n")
    writer.writerow(header)
    writer.writerows(rows)
    return output.getvalue()
