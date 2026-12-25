"""Facts and the built-in explanation for a house plan."""

from affordly.domain.facts import Fact, FactKind
from affordly.domain.house import HousePlan, HouseResult


def house_facts(plan: HousePlan, result: HouseResult) -> list[Fact]:
    def cash(name: str, cents: int, meaning: str) -> Fact:
        return Fact(name, FactKind.MONEY, cents, meaning)

    facts = [
        cash("price", plan.price_cents, "price of the home"),
        cash("cash_needed", result.cash_needed_cents, "down payment plus closing costs"),
        cash("saved", plan.saved_cents, "saved so far for the home"),
        cash("income_needed", result.income_needed_cents, "yearly income lenders look for"),
        cash("payment", result.mortgage.payment_cents, "monthly mortgage payment"),
    ]
    if result.cash_gap_cents:
        facts.append(cash("cash_gap", result.cash_gap_cents, "cash still missing"))
        if result.ready_on:
            facts.append(cash("monthly", plan.monthly_cents, "monthly saving for the home"))
            facts.append(
                Fact(
                    "ready_on", FactKind.DATE, result.ready_on.isoformat(), "when the cash is ready"
                )
            )
    if result.income_gap_cents:
        facts.append(cash("income_gap", result.income_gap_cents, "yearly income still missing"))
    return facts


def house_text(result: HouseResult) -> str:
    if not result.cash_gap_cents:
        cash = "You have the {cash_needed} in cash that a {price} home needs."
    else:
        cash = (
            "A {price} home needs about {cash_needed} in cash. You have {saved}, so you are"
            " {cash_gap} short."
        )
        if result.ready_on:
            cash += " Saving {monthly} a month gets you there around {ready_on}."
    if result.income_gap_cents:
        income = (
            "Lenders would look for about {income_needed} a year in household income, which is"
            " {income_gap} more than you have."
        )
    else:
        income = "Your income is enough for the usual lender limits."
    return f"{cash} {income}"
