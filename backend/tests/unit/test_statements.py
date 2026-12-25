from datetime import date

import pytest

from runway.domain.statements import (
    ColumnMap,
    StatementError,
    clean_description,
    fingerprints,
    parse_statement,
    read_table,
    suggest_mapping,
)

HEADER_AMOUNT = """Date,Description,Amount
2026-03-01,TIM HORTONS #12,-4.50
2026-03-15,PAYROLL,2000.00
2026-03-16,NO FRILLS,-88.10
"""
NO_HEADER_SPLIT = """03/01/2026,TIM HORTONS #12,4.50,,995.50
03/15/2026,PAYROLL,,2000.00,2995.50
03/28/2026,"SMITH, JONES & CO",20.00,,2975.50
"""
SEMICOLON_FRENCH = "Date;Description;Débit;Crédit\n2026-03-01;MÉTRO;1 234,56;\n"
CARD_POSITIVE = """Transaction Date,Description,Amount
04/03/2026,UBER EATS,31.20
05/03/2026,PRESTO,20.00
06/03/2026,PAYMENT - THANK YOU,-51.20
"""


def test_file_with_header_and_signed_amount() -> None:
    found = suggest_mapping(read_table(HEADER_AMOUNT))
    assert (found.has_header, found.date_column, found.description_column) == (True, 0, 1)
    assert (found.amount_column, found.positive_is_spending) == (2, False)
    assert found.date_formats == ["%Y-%m-%d"]


def test_file_without_header_and_with_split_columns() -> None:
    found = suggest_mapping(read_table(NO_HEADER_SPLIT))
    assert not found.has_header
    assert (found.out_column, found.in_column, found.amount_column) == (2, 3, None)
    assert found.date_formats == ["%m/%d/%Y"]

    parsed = parse_statement(
        read_table(NO_HEADER_SPLIT),
        ColumnMap(False, 0, 1, "%m/%d/%Y", out_column=2, in_column=3),
    )
    assert [row.amount_cents for row in parsed.rows] == [-450, 200000, -2000]
    assert parsed.rows[2].description == "SMITH, JONES & CO"


def test_semicolons_and_decimal_commas() -> None:
    table = read_table(SEMICOLON_FRENCH)
    parsed = parse_statement(table, ColumnMap(True, 0, 1, "%Y-%m-%d", out_column=2, in_column=3))
    assert parsed.rows[0].amount_cents == -123456


def test_ambiguous_dates_are_reported_and_card_sign_is_detected() -> None:
    found = suggest_mapping(read_table(CARD_POSITIVE))
    assert found.date_formats == ["%m/%d/%Y", "%d/%m/%Y"]
    assert found.positive_is_spending


def test_unreadable_rows_are_skipped_by_line_and_never_guessed() -> None:
    text = (
        HEADER_AMOUNT + "Total,,1907.40\n2026-02-30,GHOST,-1\n2026-03-20,,-5\n2026-03-20,ZERO,0\n"
    )
    parsed = parse_statement(read_table(text), ColumnMap(True, 0, 1, "%Y-%m-%d", amount_column=2))
    assert len(parsed.rows) == 3
    assert parsed.skipped_lines == [5, 6, 7, 8]


@pytest.mark.parametrize(
    "text",
    ["", "\n\n", "just one line", "a,b\n1,2", "PK\x03\x04zip,a,b", "a,b,c\x00", "%PDF-1,2,3"],
)
def test_files_that_are_not_statements(text: str) -> None:
    with pytest.raises(StatementError):
        read_table(text)


def test_header_only_file() -> None:
    with pytest.raises(StatementError, match="no transactions"):
        suggest_mapping(read_table("Date,Description,Amount\n"))


def test_too_many_rows() -> None:
    with pytest.raises(StatementError, match="rows"):
        read_table("2026-01-01,A,1\n" * 20_001)


def test_mapping_needs_one_kind_of_amount() -> None:
    with pytest.raises(StatementError):
        ColumnMap(True, 0, 1, "%Y-%m-%d")
    with pytest.raises(StatementError):
        ColumnMap(True, 0, 1, "%Y-%m-%d", amount_column=2, out_column=3, in_column=4)
    with pytest.raises(StatementError):
        ColumnMap(True, 0, 1, "%Y", amount_column=2)


@pytest.mark.parametrize(
    ("raw", "clean"),
    [
        ("TFR 4500 1234 5678 9012", "TFR [number]"),
        ("CARD ****1234567 SHOP", "CARD [number] SHOP"),
        ("TIM  HORTONS\t#1234", "TIM HORTONS #1234"),
        ("A\u202eB\x07C", "A B C"),
    ],
)
def test_descriptions_are_cleaned(raw: str, clean: str) -> None:
    assert clean_description(raw) == clean


def test_same_file_gives_same_fingerprints_and_repeats_are_kept() -> None:
    text = "Date,Description,Amount\n" + "2026-03-01,COFFEE,-3.00\n" * 2
    mapping = ColumnMap(True, 0, 1, "%Y-%m-%d", amount_column=2)
    rows = parse_statement(read_table(text), mapping).rows
    first = fingerprints("a", rows)
    assert len(set(first)) == 2
    assert first == fingerprints("a", rows)
    assert not set(first) & set(fingerprints("b", rows))
    assert rows[0].posted_on == date(2026, 3, 1)
