"""The tools Claude may call. Each one asks an existing calculation and picks what to share.

A toolbox holds one person's numbers, already loaded. It has no database session and no user ID,
so no input, however strange, can reach another person or change anything.
"""

from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Any

from anthropic import transform_schema
from anthropic.types import ToolParam
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from affordly.ai.agent import Section, ToolError, ToolResult
from affordly.domain.affordability import Verdict, monthly_surplus
from affordly.domain.affordability_text import affordability_facts
from affordly.domain.categorize import is_person_to_person
from affordly.domain.claims import amounts_in
from affordly.domain.facts import Fact, FactKind
from affordly.domain.goal_check import GoalCheck, GoalOutcome, check_goal, verdict_with_goal
from affordly.domain.goals import Goal, project_goal
from affordly.domain.money import MAX_CENTS, parse_amount
from affordly.domain.periods import add_months
from affordly.domain.upcoming import upcoming_bills
from affordly.services.affordability import Assessment, assess
from affordly.services.snapshot import Snapshot

MAX_BILLS = 40
MAX_YEARS_AHEAD = 10
_PURCHASE_FACTS = frozenset(
    {
        "price", "spare_now", "left_after", "gap", "monthly_free", "monthly_short", "months",
        "afford_date", "sooner_months", "sooner_date",
    }
)  # fmt: skip


class _Input(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class NoInput(_Input):
    pass


class BillsInput(_Input):
    days: int = Field(ge=1, le=90, description="How many days ahead to look, from 1 to 90.")


class PurchaseInput(_Input):
    prices: list[str] = Field(
        min_length=1,
        max_length=10,
        description=(
            'The price of each thing, exactly as the person gave it, such as ["249.00"]. For two'
            " at the same price, list it twice. The app adds them up."
        ),
    )
    goal: str | None = Field(
        description='The id of the goal to protect, such as "goal_1", from get_goals. Or null.'
    )
    needed_by: str | None = Field(
        description=(
            "When the person needs the goal, as YYYY-MM-DD, only if they said so. Null uses the"
            " goal's own deadline."
        )
    )


def _money(name: str, cents: int, meaning: str) -> Fact:
    return Fact(name, FactKind.MONEY, cents, meaning)


def _date(name: str, day: date, meaning: str) -> Fact:
    return Fact(name, FactKind.DATE, day.isoformat(), meaning)


def _safe_name(name: str) -> str:
    """People's names in e-transfers are not needed to answer, so they are not sent."""
    return "Transfer to a person" if is_person_to_person(name) else name


@dataclass
class MoneyTools:
    snapshot: Snapshot
    question: str
    price_cents: int | None = None
    _simulated: list[tuple[Verdict, bool]] = field(default_factory=list)

    def definitions(self) -> list[ToolParam]:
        return TOOL_DEFINITIONS

    def run(self, name: str, tool_input: object) -> ToolResult:
        if name not in _TOOLS:
            raise ToolError(f"There is no such tool. Use one of: {', '.join(_TOOLS)}.")
        _, shape, function = _TOOLS[name]
        try:
            checked = shape.model_validate(tool_input)
        except ValidationError as exc:
            problems = [
                f"{'.'.join(str(part) for part in error['loc']) or 'input'}: {error['msg']}"
                for error in exc.errors(include_input=False, include_url=False)
            ]
            raise ToolError(f"Wrong input. {'; '.join(problems)}") from exc
        return ToolResult(function(self, checked))

    def verdicts(self) -> set[str]:
        """Once a goal is part of the answer, a verdict that ignores it no longer counts."""
        with_goal = {verdict.value for verdict, has_goal in self._simulated if has_goal}
        return with_goal or {verdict.value for verdict, _ in self._simulated}

    def _assess(self, price_cents: int) -> Assessment:
        assessment = assess(self.snapshot, price_cents)
        if assessment is None:
            raise ToolError("Pay, payday, bank balance or spending is missing, so nobody can say.")
        return assessment

    def monthly_surplus(self, _: NoInput) -> list[Section]:
        money = self._assess(0).money
        surplus = monthly_surplus(money, self.snapshot.all_goals)
        left = surplus.left_over_cents
        return [
            Section(
                [
                    _money("monthly_pay", money.income_cents, "Average monthly pay"),
                    _money(
                        "usual_spending", money.typical_spending_cents, "Usual monthly spending"
                    ),
                    _money(
                        "scheduled_payments",
                        money.scheduled_monthly_cents,
                        "Scheduled payments, a month",
                    ),
                    _money("goal_saving", surplus.goal_saving_cents, "Saved for goals, a month"),
                    _money("left_over", left, "Left over each month")
                    if left >= 0
                    else _money("short_each_month", -left, "Short each month"),
                ]
            )
        ]

    def safe_to_spend(self, _: NoInput) -> list[Section]:
        assessment = self._assess(0)
        answer, money = assessment.answer, assessment.money
        free = answer.spare_now_cents
        return [
            Section(
                [
                    _money("safe_to_spend", free, "Safe to spend now")
                    if free >= 0
                    else _money("short_now", -free, "Short right now"),
                    _date("next_payday", money.through, "Next payday")
                    if money.has_payday
                    else _date("through", money.through, "No regular pay, so looking ahead to"),
                    _money(
                        "held_for_bills_and_spending",
                        answer.needed_cents,
                        "Held for bills and spending until then",
                    ),
                    _money("safety_cushion", money.cushion_cents, "Safety cushion"),
                    _money("owed_on_cards", money.card_debt_cents, "Owed on cards"),
                    _money(
                        "put_by_for_bigger_bills",
                        money.set_aside_cents,
                        "Put by for bigger bills to come",
                    ),
                ]
            )
        ]

    def upcoming_bills(self, asked: BillsInput) -> list[Section]:
        today = self.snapshot.today
        through = today + timedelta(days=asked.days)
        bills = upcoming_bills(self.snapshot.payment_plan, self.snapshot.recurring, today, through)
        total = Section(
            [
                _money("total", sum(bill.amount_cents for bill in bills), "Total of these bills"),
                Fact("bill_count", FactKind.COUNT, len(bills), "Bills"),
                Fact("days_covered", FactKind.DAYS, asked.days, "Looking ahead"),
                _date("through", through, "Until"),
            ]
        )
        return [total] + [
            Section(
                [
                    _money("amount", bill.amount_cents, "Amount"),
                    _date("due", bill.due, "Expected around" if bill.is_estimate else "Due"),
                ],
                _safe_name(bill.name),
            )
            for bill in bills[:MAX_BILLS]
        ]

    def goals(self, _: NoInput) -> list[Section]:
        goals = self.snapshot.all_goals
        if not goals:
            return [Section([Fact("goal_count", FactKind.COUNT, 0, "Goals")])]
        return [self._goal(f"goal_{n}", goal) for n, goal in enumerate(goals, start=1)]

    def _goal(self, goal_id: str, goal: Goal) -> Section:
        projection = project_goal(goal, self.snapshot.today)
        facts = [
            Fact("id", FactKind.TEXT, goal_id, "Goal"),
            Fact("status", FactKind.TEXT, projection.status.replace("_", " "), "Status"),
            _money("target", goal.target_cents, "Target"),
            _money("saved", goal.saved_cents, "Saved so far"),
            _money("still_needed", goal.remaining_cents, "Still needed"),
            _money("saving_each_month", goal.active_monthly_cents, "Saving each month"),
        ]
        if goal.deadline:
            facts.append(_date("deadline", goal.deadline, "Deadline"))
        if projection.projected_date:
            facts.append(_date("ready_on", projection.projected_date, "Ready at this pace"))
        if projection.required_monthly_cents:
            facts.append(
                _money(
                    "monthly_needed_for_deadline",
                    projection.required_monthly_cents,
                    "Monthly amount that meets the deadline",
                )
            )
        return Section(facts, goal.name)

    def simulate_purchase(self, asked: PurchaseInput) -> list[Section]:
        price = self._total(asked.prices)
        goal = self._find_goal(asked.goal) if asked.goal else None
        if asked.needed_by and goal is None:
            raise ToolError("needed_by only works together with a goal.")
        needed_by = self._future_date(asked.needed_by) if asked.needed_by else None

        assessment = self._assess(price)
        answer = assessment.answer
        verdict, about_goal = answer.verdict, []
        if goal:
            check = check_goal(answer, goal, needed_by, self.snapshot.today)
            verdict = verdict_with_goal(answer, check)
            about_goal = [Section(_goal_check_facts(check), goal.name)]
        self._simulated.append((verdict, goal is not None))

        facts = [
            Fact("verdict", FactKind.TEXT, verdict.value, "Answer"),
            *(
                Fact(fact.id, fact.kind, fact.value, fact.meaning[0].upper() + fact.meaning[1:])
                for fact in affordability_facts(answer, assessment.money)
                if fact.id in _PURCHASE_FACTS
            ),
        ]
        return [Section(facts), *about_goal]

    def _total(self, prices: Sequence[str]) -> int:
        said = amounts_in(self.question) | ({self.price_cents} if self.price_cents else set())
        total = 0
        for text in prices:
            try:
                cents = parse_amount(text)
            except ValueError as exc:
                raise ToolError('Write each price like "249.00".') from exc
            if cents not in said:
                raise ToolError(
                    "That price is not in the question. Never guess one. If the person gave no"
                    ' price, reply with kind "needs_price".'
                )
            total += cents
        if not 0 < total <= MAX_CENTS:
            raise ToolError("The price must be more than zero.")
        return total

    def _find_goal(self, goal_id: str) -> Goal:
        for number, goal in enumerate(self.snapshot.all_goals, start=1):
            if goal_id == f"goal_{number}":
                return goal
        raise ToolError("There is no goal with that id. Call get_goals to see them.")

    def _future_date(self, text: str) -> date:
        try:
            day = date.fromisoformat(text)
        except ValueError as exc:
            raise ToolError("Write needed_by as YYYY-MM-DD.") from exc
        today = self.snapshot.today
        if not today < day <= add_months(today, MAX_YEARS_AHEAD * 12):
            raise ToolError("needed_by must be after today and within ten years.")
        return day


_OUTCOMES = {
    GoalOutcome.NO_DATE: "no date to meet",
    GoalOutcome.ON_TIME: "on time with the planned saving, and the purchase does not slow it",
    GoalOutcome.NEEDS_TOP_UP: "on time only if the shortfall is moved over from free money",
    GoalOutcome.PURCHASE_BLOCKS: "free money could cover the shortfall, but not after buying this",
    GoalOutcome.LATE_ANYWAY: "not ready by then, with or without this purchase",
}


def _goal_check_facts(check: GoalCheck) -> list[Fact]:
    facts = [Fact("outcome", FactKind.TEXT, _OUTCOMES[check.outcome], "What happens to it")]
    if check.needed_by:
        facts.append(_date("needed_by", check.needed_by, "Needed by"))
    if check.finish_date:
        facts.append(_date("ready_on", check.finish_date, "Ready at this pace"))
    if check.shortfall_cents:
        facts.append(_money("shortfall", check.shortfall_cents, "Missing on that date"))
    return facts


type _Function = Callable[[MoneyTools, Any], list[Section]]

_TOOLS: dict[str, tuple[str, type[_Input], _Function]] = {
    "get_monthly_surplus": (
        "What is left of a usual month's pay after usual spending, scheduled payments and saving"
        " for goals. Use it for questions about how much the person can save or has left over"
        " each month.",
        NoInput,
        MoneyTools.monthly_surplus,
    ),
    "get_safe_to_spend": (
        "What the person can spend right now, after bills and usual spending until payday (or for"
        " 30 days if they have no pay right now), card debt, bigger bills to come and their safety"
        " cushion. Use it for questions with no particular purchase.",
        NoInput,
        MoneyTools.safe_to_spend,
    ),
    "get_upcoming_bills": (
        "Bills and subscriptions expected in the coming days, soonest first, with their total.",
        BillsInput,
        MoneyTools.upcoming_bills,
    ),
    "get_goals": (
        "Every savings goal with its id, amounts, deadline, and when it will be ready at the"
        " current pace. Call it whenever a question mentions something the person is saving for.",
        NoInput,
        MoneyTools.goals,
    ),
    "simulate_purchase": (
        "Works out if the person can buy something now, must wait, or cannot, and changes"
        " nothing. Returns the verdict: yes, not_yet or no. With a goal, the verdict covers the"
        " purchase and the goal together. monthly_free is what is left over each month, and"
        " sooner_date is when they could buy it if they paused saving for goals.",
        PurchaseInput,
        MoneyTools.simulate_purchase,
    ),
}

TOOL_DEFINITIONS: list[ToolParam] = [
    {
        "name": name,
        "description": description,
        "input_schema": transform_schema(shape),
        "strict": True,
    }
    for name, (description, shape, _) in _TOOLS.items()
]
