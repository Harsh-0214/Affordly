import pytest
from hypothesis import given
from hypothesis import strategies as st

from affordly.domain.categories import Category
from affordly.domain.drafts import DraftRejected, check_choices, check_draft
from affordly.domain.facts import Fact, FactKind, Segment

FACTS = [
    Fact("price", FactKind.MONEY, 90_000, "price"),
    Fact("spare_now", FactKind.MONEY, 40_000, "money free now"),
]


def check(text: str, verdict: str = "not_yet") -> list[Segment]:
    return check_draft(text, verdict, FACTS, "not_yet")


def test_a_good_draft_becomes_segments() -> None:
    assert check("You have {spare_now} free. It may take a little while.") == [
        Segment(text="You have "),
        Segment(fact="spare_now"),
        Segment(text=" free. It may take a little while."),
    ]


@pytest.mark.parametrize(
    ("text", "reason"),
    [
        ("You have {savings} free.", "unknown fact"),
        ("You are nearly there.", "no facts used"),
        ("It costs {price}, about 900.", "number"),
        ("It costs {price}, about ٩٠٠.", "number"),
        ("It costs {price}, about Ⅸ.", "number"),
        ("It costs {price}, about ½ of it.", "number"),
        ("It costs {price}, about 九百.", "number"),
        ("It costs {price}, nearly nine hundred.", "number word"),
        ("It costs {price}, twice what you have.", "number word"),
        ("It costs {price}. Wait until May.", "number word"),
        ("It costs ${price}.", "symbol"),
        ("It costs {price} €", "symbol"),
        ("{price} is most of it, ninety%", "symbol"),
        ("{price} <b>now</b>", "symbol"),
        ("{price} {Price}", "symbol"),
        ("{price} }", "symbol"),
        ("{price}\nnext line", "symbol"),
        ("{price} \u202etxet", "symbol"),
        ("{price} see https://example", "link"),
        ("{price} see evil.com now", "link"),
        ("{price} " + "a" * 700, "too long"),
    ],
)
def test_bad_drafts_are_refused(text: str, reason: str) -> None:
    with pytest.raises(DraftRejected, match=f"^{reason}$"):
        check(text)


def test_a_different_verdict_is_refused() -> None:
    with pytest.raises(DraftRejected, match="verdict"):
        check("You have {spare_now} free.", verdict="yes")


@given(st.text(max_size=60), st.text(max_size=60))
def test_accepted_text_never_holds_a_figure(before: str, after: str) -> None:
    try:
        segments = check(f"{before}{{price}}{after}")
    except DraftRejected:
        return
    for segment in segments:
        text = segment.text or ""
        assert not any(ch.isnumeric() for ch in text)
        assert "$" not in text


def test_choices_are_limited_to_known_merchants_and_spending_categories() -> None:
    choices = {0: "dining", 1: "unsure", 2: "income", 3: "transfers", 4: "uncategorized", 9: "fees"}
    assert check_choices(choices, 5) == {0: Category.DINING}
    assert check_choices({-1: "dining"}, 5) == {}
