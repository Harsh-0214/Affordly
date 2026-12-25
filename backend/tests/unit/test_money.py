import pytest

from affordly.domain.money import ceil_div, decimal_text, format_cents, parse_amount


@pytest.mark.parametrize(
    ("text", "cents"),
    [
        ("12.34", 1234),
        ("$1,234.56", 123456),
        ("-12.00", -1200),
        ("−12.00", -1200),
        ("(12.00)", -1200),
        ("12.00-", -1200),
        ("1 234,56", 123456),
        ("12,5", 1250),
        ("1,234", 123400),
        ("CAD 5", 500),
        (".5", 50),
        ("+7.10", 710),
        ("10.00 CR", 1000),
        ("10.00 DR", -1000),
        ("0.005", 1),
    ],
)
def test_parse_amount_reads_bank_styles(text: str, cents: int) -> None:
    assert parse_amount(text) == cents


@pytest.mark.parametrize(
    "text", ["", "abc", "1.2.3", "--5", "1,23,456", "NaN", "inf", "1e5", "=1+1", "٣", "9" * 40]
)
def test_parse_amount_refuses_anything_unclear(text: str) -> None:
    with pytest.raises(ValueError):
        parse_amount(text)


def test_formatting() -> None:
    assert format_cents(-123456) == "-$1,234.56"
    assert format_cents(5) == "$0.05"
    assert decimal_text(-5) == "-0.05"


def test_ceil_div() -> None:
    assert ceil_div(10, 3) == 4
    assert ceil_div(9, 3) == 3
    with pytest.raises(ValueError):
        ceil_div(1, 0)
