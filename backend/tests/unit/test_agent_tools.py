import json
from dataclasses import fields, replace
from datetime import date

import pytest

from affordly.ai.agent import ToolError
from affordly.domain.payments import Payment, PaymentFrequency, plan_payments
from affordly.services.affordability import assess
from affordly.services.agent_tools import TOOL_DEFINITIONS, MoneyTools
from evals.people import PEOPLE, TODAY

MAYA = PEOPLE["maya"]


def run(name: str, tool_input: object, question: str = "Is $249 ok?") -> list[dict[str, str]]:
    result = MoneyTools(MAYA, question).run(name, tool_input)
    sections: list[dict[str, str]] = json.loads(result.as_json())
    return sections


def purchase(**changes: object) -> dict[str, object]:
    return {"prices": ["249"], "goal": None, "needed_by": None} | changes


def test_no_tool_can_name_a_person_or_reach_the_database() -> None:
    inputs = {name for tool in TOOL_DEFINITIONS for name in tool["input_schema"]["properties"]}  # type: ignore[attr-defined]
    assert inputs == {"days", "prices", "goal", "needed_by"}
    assert all(tool["strict"] for tool in TOOL_DEFINITIONS)
    assert {field.name for field in fields(MoneyTools)} == {
        "snapshot", "question", "price_cents", "_simulated",
    }  # fmt: skip


def test_figures_are_the_ones_the_app_shows() -> None:
    assessment = assess(MAYA, 24_900)
    assert assessment is not None
    [safe] = run("get_safe_to_spend", {})
    assert safe["safe_to_spend"] == "$2,810.45"
    [surplus] = run("get_monthly_surplus", {})
    assert surplus["left_over"] == "$2,272.51"
    [bought] = run("simulate_purchase", purchase())
    assert bought == {
        "verdict": "yes", "price": "$249.00", "spare_now": "$2,810.45",
        "monthly_free": "$2,272.51", "left_after": "$2,561.45",
    }  # fmt: skip


def test_goals_and_a_purchase_together() -> None:
    lisbon, _ = run("get_goals", {})
    assert (lisbon["id"], lisbon["ready_on"]) == ("goal_1", "June 10, 2026")
    _, trip = run("simulate_purchase", purchase(goal="goal_1", needed_by="2026-05-31"))
    assert (trip["needed_by"], trip["shortfall"]) == ("May 31, 2026", "$250.00")


def test_bills_hide_the_names_of_people() -> None:
    rent = Payment("p", "Interac e-Transfer Jane Doe", 5_000, PaymentFrequency.MONTHLY, TODAY)
    plan = plan_payments([rent], MAYA.recurring, TODAY)
    tools = MoneyTools(replace(MAYA, payment_plan=plan), "bills?")
    shown = tools.run("get_upcoming_bills", {"days": 30}).as_json()
    assert "Transfer to a person" in shown
    assert "Jane" not in shown
    assert json.loads(shown)[0]["days_covered"] == "30 days"


@pytest.mark.parametrize(
    ("name", "tool_input"),
    [
        ("delete_goal", {}),
        ("get_goals", {"user_id": "someone-else"}),
        ("get_goals", "nothing"),
        ("get_upcoming_bills", {}),
        ("get_upcoming_bills", {"days": 0}),
        ("get_upcoming_bills", {"days": 91}),
        ("get_upcoming_bills", {"days": "30"}),
        ("simulate_purchase", purchase(prices=[])),
        ("simulate_purchase", purchase(prices=["250"])),
        ("simulate_purchase", purchase(prices=["-249"])),
        ("simulate_purchase", purchase(prices=["about 249"])),
        ("simulate_purchase", purchase(prices=["249"] * 11)),
        ("simulate_purchase", purchase(goal="goal_3")),
        ("simulate_purchase", purchase(needed_by="2026-06-30")),
        ("simulate_purchase", purchase(goal="goal_1", needed_by="June")),
        ("simulate_purchase", purchase(goal="goal_1", needed_by="2026-03-10")),
        ("simulate_purchase", purchase(goal="goal_1", needed_by="2050-01-01")),
    ],
)
def test_bad_input_is_an_error_claude_can_read(name: str, tool_input: object) -> None:
    with pytest.raises(ToolError):
        run(name, tool_input)


def test_a_person_without_goals() -> None:
    result = MoneyTools(replace(MAYA, goals=[]), "").run("get_goals", {})
    assert json.loads(result.as_json()) == [{"goal_count": "0"}]


def test_missing_details_are_an_error() -> None:
    with pytest.raises(ToolError):
        MoneyTools(replace(MAYA, income_cents=None), "").run("get_safe_to_spend", {})


def test_the_eval_date_is_fixed() -> None:
    assert date(2026, 3, 10) == TODAY
