"""The evals must be sound before their score means anything. These checks need no key."""

from collections import Counter

from affordly.ai.fake import fake_agent
from evals.cases import CASES, Group, expected, expected_tools
from evals.grade import run_case, summary


def test_there_are_forty_cases_and_ten_are_held_back() -> None:
    assert (
        len(CASES)
        == len({case.id for case in CASES})
        == len({c.question + c.person for c in CASES})
        == 40
    )
    assert sum(case.held_back for case in CASES) == 10
    assert {case.group for case in CASES} == set(Group)


def test_each_group_holds_what_its_name_says() -> None:
    names = {Group.YES: "yes", Group.NO: "no", Group.NOT_YET: "not_yet"}
    for case in CASES:
        if case.group in names:
            assert expected(case) == names[case.group], case.id


def test_goal_questions_cover_every_verdict() -> None:
    found = Counter(expected(case) for case in CASES if case.group is Group.GOAL)
    assert set(found) == {"yes", "no", "not_yet"}


def test_every_tool_is_needed_by_some_case() -> None:
    needed = {tool for case in CASES for tool in expected_tools(case)}
    assert len(needed) == 5


async def test_the_grader_tells_right_from_wrong() -> None:
    cases = {case.id: case for case in CASES}
    good, _ = await run_case(fake_agent(), cases["yes-1"])
    assert (good.right_verdict, good.right_tools, good.unsupported_shown) == (True, True, [])
    # The fake does not know what a bill is, so it uses the wrong tool.
    bad, _ = await run_case(fake_agent(), cases["info-4"])
    assert not bad.right_tools
    assert summary([good, bad], 0.5)["right_tools"] == 1
