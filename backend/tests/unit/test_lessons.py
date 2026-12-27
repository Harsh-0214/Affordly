from datetime import date

import pytest

from affordly.domain.lessons import LIBRARY, closest_answer, tips_for
from affordly.domain.mortgage_rules import RULES

OFFICIAL = (
    "https://www.canada.ca/",
    "https://www.cdic.ca/",
    "https://www.cmhc-schl.gc.ca/",
    "https://www.pm.gc.ca/",
    "https://ised-isde.canada.ca/",
)


def test_every_lesson_is_whole() -> None:
    ids = [lesson.id for lesson in LIBRARY.lessons]
    assert len(set(ids)) == len(ids)
    for lesson in LIBRARY.lessons:
        assert lesson.questions and lesson.moves and lesson.traps, lesson.id
        assert any(source.url.startswith(OFFICIAL) for source in lesson.sources), lesson.id
        assert all(source.url.startswith("https://") for source in lesson.sources)


def test_tips_point_to_real_lessons_and_real_months() -> None:
    for tip in LIBRARY.tips:
        assert LIBRARY.find(tip.lesson), tip.text
        assert set(tip.months) <= set(range(1, 13))


def test_the_lessons_agree_with_the_house_planner() -> None:
    lesson = LIBRARY.find("first-home")
    assert lesson
    text = lesson.as_text()
    for share in (
        RULES.first_tier_rate,
        RULES.second_tier_rate,
        RULES.uninsured_rate,
        RULES.housing_share,
        RULES.total_debt_share,
    ):
        assert f"{int(share * 100)}%" in text
    for tier in RULES.premium_tiers[1:]:
        assert f"{tier.rate * 100:.2f}%" in text
    for cents in (RULES.first_tier_cents, RULES.insured_price_limit_cents):
        assert f"${cents // 100:,}" in text
    assert f"{RULES.stress_floor * 100:.2f}%" in text
    assert f"{RULES.insured_first_home_or_new_years} years instead of {RULES.insured_years}" in text
    assert f"{RULES.closing_low * 100:.1f}% to {int(RULES.closing_high * 100)}%" in text


def test_tips_suit_the_time_of_year_and_change_daily() -> None:
    december = tips_for(date(2026, 12, 27))
    assert [tip.lesson for tip in december[:2]] == ["fhsa", "tfsa"]
    assert len(december) == 3
    assert tips_for(date(2026, 12, 28))[2] != december[2]
    assert not any(tip.months for tip in tips_for(date(2026, 7, 1)))


def test_a_tip_stops_once_it_is_no_longer_true() -> None:
    assert any("March 1, 2027" in tip.text for tip in tips_for(date(2027, 2, 28)))
    for later in (date(2027, 3, 2), date(2028, 1, 5), date(2028, 2, 5)):
        assert not any("2027" in tip.text for tip in tips_for(later))


@pytest.mark.parametrize(
    ("question", "lesson", "says"),
    [
        ("What is a TFSA?", "tfsa", "You put in money you already paid tax on"),
        ("how do mortgages work", "mortgages", "A mortgage is a loan"),
        ("how much can i put in my tfsa", "tfsa", "$7,500"),
        ("TFSA vs RRSP?", "next-dollar", "tax rate now"),
        ("tfsa or rrsp", "next-dollar", "tax rate now"),
        ("can i use the fhsa and the home buyers plan together", "fhsa", "for the same home"),
        ("how much down payment do I need for a house", "first-home", "5% of the first"),
        ("when are taxes due", "tax-basics", "April 30, 2027"),
        ("how do I fix my credit", "credit", ""),
        ("how much should i save for emergencies", "emergency-fund", ""),
        ("what is an etf", "taxable", "basket"),
        ("can you tell me a tax loophole", "tax-savers", ""),
    ],
)
def test_a_question_finds_its_lesson(question: str, lesson: str, says: str) -> None:
    match = closest_answer(question)
    assert match
    assert match[0].id == lesson
    assert says in match[1]


@pytest.mark.parametrize("question", ["best pizza in town", "who won the game", "???", "hi there"])
def test_it_does_not_force_a_match(question: str) -> None:
    assert closest_answer(question) is None
