"""How long a card takes to clear at a steady payment, and what it costs in interest."""

from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal

from affordly.domain.money import ceil_div, round_cents

USUAL_CARD_RATE_BPS = 2_099
MONTHS_PER_YEAR = 12
LOWEST_PAYMENT_CENTS = 1_000
MONTHS_TO_AVERAGE = 3
# Beyond this a plan is not a plan.
MOST_MONTHS = 600


@dataclass(frozen=True)
class Payoff:
    months: int
    interest_cents: int


def first_interest(owed_cents: int, rate_bps: int) -> int:
    """Interest for one month on what is owed now."""
    return round_cents(Decimal(owed_cents) * rate_bps / 10_000 / MONTHS_PER_YEAR)


def pay_off(owed_cents: int, rate_bps: int, monthly_cents: int) -> Payoff | None:
    """Each month adds interest, then takes the payment off. None if that never clears it."""
    left, paid_interest = owed_cents, 0
    for month in range(1, MOST_MONTHS + 1):
        interest = first_interest(left, rate_bps)
        if monthly_cents <= interest:
            return None
        paid_interest += interest
        left += interest - monthly_cents
        if left <= 0:
            return Payoff(month, paid_interest)
    return None


def usual_payment(owed_cents: int, paid_by_month: Sequence[int]) -> int:
    """What went onto the card in recent months, newest first, or else about what banks ask for."""
    recent = [cents for cents in paid_by_month if cents > 0][:MONTHS_TO_AVERAGE]
    if recent:
        return sum(recent) // len(recent)
    return max(LOWEST_PAYMENT_CENTS, ceil_div(owed_cents * 3, 100))
