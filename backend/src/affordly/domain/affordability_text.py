"""Facts and the built-in explanation for an affordability answer."""

from affordly.domain.affordability import Answer, MoneyNow, Reason
from affordly.domain.facts import Fact, FactKind


def affordability_facts(answer: Answer, money: MoneyNow) -> list[Fact]:
    def cash(name: str, cents: int, meaning: str) -> Fact:
        return Fact(name, FactKind.MONEY, cents, meaning)

    facts = [
        cash("price", answer.price_cents, "price of the item"),
        cash("cash", money.cash_cents, "money in the bank now"),
        cash("cushion", money.cushion_cents, "safety cushion that stays untouched"),
        *(
            [
                cash("until_payday", answer.needed_cents, "bills and spending before next payday"),
                Fact("next_payday", FactKind.DATE, money.through.isoformat(), "next payday"),
                cash("income", money.income_cents, "average monthly take-home pay"),
            ]
            if money.has_payday
            else [
                cash("month_ahead", answer.needed_cents, "bills and spending in the next 30 days"),
                Fact("through", FactKind.DATE, money.through.isoformat(), "last of those 30 days"),
                cash("income", money.income_cents, "regular pay a month, as they have no job now"),
            ]
        ),
        cash("typical_spending", money.typical_spending_cents, "usual monthly spending"),
    ]
    if answer.card_debt_cents:
        facts.append(cash("card_debt", answer.card_debt_cents, "owed on credit cards"))
    if answer.set_aside_cents:
        facts.append(
            cash("set_aside", answer.set_aside_cents, "held back for bigger bills still to come")
        )
    if money.scheduled_monthly_cents:
        facts.append(
            cash(
                "scheduled_monthly", money.scheduled_monthly_cents,
                "monthly share of scheduled payments not in usual spending",
            )
        )  # fmt: skip
    if answer.spare_now_cents > 0:
        facts.append(cash("spare_now", answer.spare_now_cents, "money free to spend now"))
    if answer.goal_saving_cents:
        facts.append(cash("goal_saving", answer.goal_saving_cents, "monthly saving for goals"))
    if answer.monthly_free_cents > 0:
        facts.append(cash("monthly_free", answer.monthly_free_cents, "money left over each month"))
    if answer.monthly_free_cents < 0:
        facts.append(
            cash(
                "monthly_short", -answer.monthly_free_cents, "monthly spending and saving above pay"
            )
        )
    if answer.gap_cents:
        facts.append(cash("gap", answer.gap_cents, "how much is missing today"))
    else:
        left = answer.spare_now_cents - answer.price_cents
        facts.append(cash("left_after", left, "money still free after buying"))
    if answer.gap_cents and answer.months is not None and answer.afford_date is not None:
        facts.append(Fact("months", FactKind.MONTHS, answer.months, "wait before it is affordable"))
        facts.append(
            Fact(
                "afford_date",
                FactKind.DATE,
                answer.afford_date.isoformat(),
                "when it is affordable",
            )
        )
    if answer.sooner:
        facts += [
            Fact(
                "sooner_months", FactKind.MONTHS, answer.sooner.months,
                "wait if goal saving is paused, and how much later goals finish",
            ),
            Fact(
                "sooner_date", FactKind.DATE, answer.sooner.buy_date.isoformat(),
                "when it is affordable if goal saving is paused",
            ),
        ]  # fmt: skip
    return facts


def _held_back(answer: Answer) -> list[str]:
    held = []
    if answer.card_debt_cents:
        held.append("{card_debt} you owe on cards")
    if answer.set_aside_cents:
        held.append("{set_aside} set aside for bigger bills to come")
    return [f"That already allows for {' and '.join(held)}."] if held else []


_NEEDS = {
    True: "your bills until payday",
    False: "your bills and usual spending for the next 30 days",
}


def affordability_text(answer: Answer) -> str:
    if answer.reason is Reason.COVERED:
        parts = [
            "You have {spare_now} free to spend after"
            f" {_NEEDS[answer.has_payday]} and your safety cushion. Buying this leaves"
            " {left_after}."
        ]
        parts += _held_back(answer)
        if answer.goal_saving_cents:
            parts.append("It does not slow down your goals.")
        if answer.monthly_free_cents < 0:
            parts.append(
                "One thing to watch: your usual spending and goals add up to {monthly_short} more"
                " than your pay each month."
                if answer.has_payday
                else "With no regular pay right now, a usual month takes about {monthly_short} out"
                " of what you have. Keep that much in mind before you say yes."
            )
        return " ".join(parts)

    have = (
        "You have {spare_now} free to spend right now, so you are {gap} short."
        if answer.spare_now_cents > 0
        else f"After {_NEEDS[answer.has_payday]} and your safety cushion, nothing is free to spend"
        " right now. You are {gap} short."
    )
    match answer.reason:
        case Reason.SAVE_FIRST:
            then = (
                "You usually have {monthly_free} left over each month, so you could buy it around"
                " {afford_date}."
            )
            if answer.goal_saving_cents:
                then += " Waiting until then keeps your goals on schedule."
        case Reason.TAKES_TOO_LONG:
            then = (
                "With {monthly_free} left over each month, saving for it would take more than two"
                " years."
            )
        case _ if not answer.has_payday:
            then = (
                "While there is no regular pay coming in, your savings have a bigger job: looking"
                " after you. Let this one wait, and ask again once pay starts."
            )
        case _:
            then = (
                "Your usual spending and goals use up your pay, so there is nothing left over to"
                " save for it."
            )
    return " ".join([have, *_held_back(answer), then])
