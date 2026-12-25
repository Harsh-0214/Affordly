import csv
import io

import pytest
from hypothesis import given
from hypothesis import strategies as st

from affordly.domain.export import plain_amount, safe_cell, to_csv


@pytest.mark.parametrize("text", ["=1+1", "+1", "-1", "@SUM(A1)", "\t=1", "  =cmd|'/c calc'!A0"])
def test_formulas_are_disarmed(text: str) -> None:
    assert safe_cell(text) == f"'{text}"


def test_ordinary_text_is_untouched() -> None:
    assert safe_cell("TIM HORTONS #12") == "TIM HORTONS #12"


@pytest.mark.parametrize(
    ("cents", "text"), [(0, "0.00"), (-5, "-0.05"), (123_456, "1234.56"), (-100, "-1.00")]
)
def test_amounts(cents: int, text: str) -> None:
    assert plain_amount(cents) == text


@given(st.text(alphabet=st.characters(exclude_categories=["Cs"], exclude_characters="\x00\r\n")))
def test_cells_survive_a_round_trip(text: str) -> None:
    [_, [cell]] = csv.reader(io.StringIO(to_csv(["A"], [[safe_cell(text) or "-"]])))
    assert cell in {text, f"'{text}", "-"}
    assert not cell.lstrip().startswith(("=", "+", "@"))
