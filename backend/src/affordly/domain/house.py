"""House planning: cash needed, what the income supports, the gap, and what would close it."""

from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import date
from decimal import Decimal, localcontext
from enum import StrEnum

from affordly.domain.goals import months_to_cover
from affordly.domain.money import ceil_cents, ceil_div, round_cents
from affordly.domain.mortgage_rules import RULES, MortgageRules
from affordly.domain.periods import add_months

DEFAULT_PROPERTY_TAX = Decimal("0.01")
DEFAULT_HEATING_CENTS = 15_000
SAVING_HORIZON_MONTHS = 36
HIGHEST_PRICE_CENTS = 1_000_000_000


class Province(StrEnum):
    AB = "AB"
    BC = "BC"
    MB = "MB"
    NB = "NB"
    NL = "NL"
    NS = "NS"
    NT = "NT"
    NU = "NU"
    ON = "ON"
    PE = "PE"
    QC = "QC"
    SK = "SK"
    YT = "YT"


@dataclass(frozen=True)
class HousePlan:
    price_cents: int
    province: Province
    saved_cents: int
    monthly_cents: int
    down_payment_cents: int | None
    """None means the smallest one allowed."""
    gross_income_cents: int
    """Household income before tax, per year."""
    debt_cents: int
    rate_bps: int
    amortization_years: int
    first_home_or_new: bool
    property_tax_cents: int | None
    heating_cents: int | None
    condo_fee_cents: int


@dataclass(frozen=True)
class Mortgage:
    down_payment_cents: int
    minimum_down_cents: int
    is_insured: bool
    premium_cents: int
    premium_tax_cents: int
    loan_cents: int
    amortization_years: int
    payment_cents: int
    stress_payment_cents: int


@dataclass(frozen=True)
class MonthlyCosts:
    property_tax_cents: int
    heating_cents: int
    condo_fee_cents: int

    @property
    def total_cents(self) -> int:
        return self.property_tax_cents + self.heating_cents + self.condo_fee_cents


class LeverKind(StrEnum):
    KEEP_SAVING = "keep_saving"
    SAVE_MORE = "save_more"
    LOWER_PRICE = "lower_price"
    LESS_DEBT = "less_debt"
    BIGGER_DOWN_PAYMENT = "bigger_down_payment"
    LONGER_LOAN = "longer_loan"


@dataclass(frozen=True)
class Lever:
    """One change that would close a gap on its own."""

    kind: LeverKind
    amount_cents: int | None = None
    ready_on: date | None = None


@dataclass(frozen=True)
class HouseResult:
    mortgage: Mortgage
    costs: MonthlyCosts
    closing_low_cents: int
    closing_high_cents: int
    cash_needed_cents: int
    cash_gap_cents: int
    ready_on: date | None
    stress_rate_bps: int
    income_needed_cents: int
    income_gap_cents: int
    price_by_income_cents: int
    price_by_savings_cents: int
    cash_levers: list[Lever]
    income_levers: list[Lever]

    @property
    def verdict(self) -> str:
        if self.cash_gap_cents and self.income_gap_cents:
            return "cash_and_income_short"
        if self.cash_gap_cents:
            return "cash_short"
        return "income_short" if self.income_gap_cents else "within_reach"

    @property
    def affordable_price_cents(self) -> int:
        return min(self.price_by_income_cents, self.price_by_savings_cents)


def minimum_down_payment(price: int, rules: MortgageRules = RULES) -> int:
    if price >= rules.insured_price_limit_cents:
        return ceil_cents(price * rules.uninsured_rate)
    first = min(price, rules.first_tier_cents)
    return ceil_cents(first * rules.first_tier_rate + (price - first) * rules.second_tier_rate)


def monthly_payment(loan: int, annual_rate: Decimal, years: int) -> int:
    """Canadian fixed-rate mortgages compound twice a year, not monthly."""
    payments = years * 12
    if annual_rate == 0:
        return ceil_div(loan, payments)
    with localcontext() as context:
        context.prec = 40
        monthly = (1 + annual_rate / 2) ** (Decimal(1) / 6) - 1
        return round_cents(loan * monthly / (1 - (1 + monthly) ** -payments))


def stress_rate(rate_bps: int, rules: MortgageRules = RULES) -> Decimal:
    return max(_rate(rate_bps) + rules.stress_added, rules.stress_floor)


def _rate(bps: int) -> Decimal:
    return Decimal(bps) / 10_000


def build_mortgage(plan: HousePlan, rules: MortgageRules = RULES) -> Mortgage:
    price = plan.price_cents
    minimum = minimum_down_payment(price, rules)
    down = min(max(plan.down_payment_cents or 0, minimum), price)
    base = price - down
    is_insured = base > price * rules.premium_tiers[0].up_to_loan_share

    years = plan.amortization_years
    premium_rate = Decimal(0)
    if is_insured:
        longest = (
            rules.insured_first_home_or_new_years if plan.first_home_or_new else rules.insured_years
        )
        years = min(years, longest)
        premium_rate = next(
            (t.rate for t in rules.premium_tiers if base <= price * t.up_to_loan_share),
            rules.premium_tiers[-1].rate,
        )
        if years > rules.surcharge_over_years:
            premium_rate += rules.surcharge_rate
    premium = round_cents(base * premium_rate)
    loan = base + premium
    tax_rate = rules.premium_sales_tax.get(plan.province, Decimal(0))
    return Mortgage(
        down_payment_cents=down,
        minimum_down_cents=minimum,
        is_insured=is_insured,
        premium_cents=premium,
        premium_tax_cents=round_cents(premium * tax_rate),
        loan_cents=loan,
        amortization_years=years,
        payment_cents=monthly_payment(loan, _rate(plan.rate_bps), years),
        stress_payment_cents=monthly_payment(loan, stress_rate(plan.rate_bps, rules), years),
    )


def monthly_costs(plan: HousePlan) -> MonthlyCosts:
    tax = plan.property_tax_cents
    if tax is None:
        tax = round_cents(plan.price_cents * DEFAULT_PROPERTY_TAX / 12)
    heating = DEFAULT_HEATING_CENTS if plan.heating_cents is None else plan.heating_cents
    return MonthlyCosts(tax, heating, plan.condo_fee_cents)


def _tested_housing(plan: HousePlan, rules: MortgageRules) -> int:
    """The monthly housing cost a lender would test against income."""
    costs = monthly_costs(plan)
    return (
        build_mortgage(plan, rules).stress_payment_cents
        + costs.property_tax_cents
        + costs.heating_cents
        + ceil_cents(costs.condo_fee_cents * rules.condo_fee_share)
    )


def income_needed(plan: HousePlan, rules: MortgageRules = RULES) -> int:
    """Yearly income before tax that passes both limits."""
    housing = _tested_housing(plan, rules)
    by_housing = ceil_cents(housing * 12 / rules.housing_share)
    by_total = ceil_cents((housing + plan.debt_cents) * 12 / rules.total_debt_share)
    return max(by_housing, by_total)


def cash_needed(plan: HousePlan, rules: MortgageRules = RULES) -> int:
    mortgage = build_mortgage(plan, rules)
    closing = ceil_cents(plan.price_cents * rules.closing_high)
    return mortgage.down_payment_cents + closing + mortgage.premium_tax_cents


def _highest(fits: Callable[[int], bool], low: int, high: int) -> int | None:
    """Binary search for the largest whole number that fits, when smaller always fits too."""
    if not fits(low):
        return None
    while low < high:
        middle = (low + high + 1) // 2
        if fits(middle):
            low = middle
        else:
            high = middle - 1
    return low


def _highest_price(fits: Callable[[int], bool], rules: MortgageRules) -> int:
    """The down payment jumps at the insured limit, so search each side of it separately.

    Prices are searched in whole dollars.
    """
    limit = rules.insured_price_limit_cents // 100

    def fits_dollars(dollars: int) -> bool:
        return fits(dollars * 100)

    above = _highest(fits_dollars, limit, HIGHEST_PRICE_CENTS // 100)
    best = above if above is not None else _highest(fits_dollars, 1, limit - 1)
    return (best or 0) * 100


def plan_house(plan: HousePlan, today: date, rules: MortgageRules = RULES) -> HouseResult:
    needed = cash_needed(plan, rules)
    gap = max(needed - plan.saved_cents, 0)
    months = months_to_cover(gap, plan.monthly_cents)
    income = income_needed(plan, rules)

    by_income = _highest_price(
        lambda price: (
            income_needed(replace(plan, price_cents=price), rules) <= plan.gross_income_cents
        ),
        rules,
    )
    smallest_down = replace(plan, down_payment_cents=None)
    by_savings = _highest_price(
        lambda price: (
            cash_needed(replace(smallest_down, price_cents=price), rules) <= plan.saved_cents
        ),
        rules,
    )
    income_gap = max(income - plan.gross_income_cents, 0)
    ready_on = None if months is None else add_months(today, months)
    return HouseResult(
        mortgage=build_mortgage(plan, rules),
        costs=monthly_costs(plan),
        closing_low_cents=ceil_cents(plan.price_cents * rules.closing_low),
        closing_high_cents=ceil_cents(plan.price_cents * rules.closing_high),
        cash_needed_cents=needed,
        cash_gap_cents=gap,
        ready_on=ready_on,
        stress_rate_bps=int(stress_rate(plan.rate_bps, rules) * 10_000),
        income_needed_cents=income,
        income_gap_cents=income_gap,
        price_by_income_cents=by_income,
        price_by_savings_cents=by_savings,
        cash_levers=_cash_levers(plan, gap, months, today) if gap else [],
        income_levers=_income_levers(plan, by_income, rules) if income_gap else [],
    )


def _cash_levers(plan: HousePlan, gap: int, months: int | None, today: date) -> list[Lever]:
    levers = []
    if months is not None:
        levers.append(Lever(LeverKind.KEEP_SAVING, plan.monthly_cents, add_months(today, months)))
    if months is None or months > SAVING_HORIZON_MONTHS:
        needed = ceil_div(gap, SAVING_HORIZON_MONTHS)
        ready_on = add_months(today, SAVING_HORIZON_MONTHS)
        levers.append(Lever(LeverKind.SAVE_MORE, needed, ready_on))
    return levers


def _income_levers(plan: HousePlan, by_income: int, rules: MortgageRules) -> list[Lever]:
    def passes(changed: HousePlan) -> bool:
        return income_needed(changed, rules) <= plan.gross_income_cents

    levers = []
    if by_income:
        levers.append(Lever(LeverKind.LOWER_PRICE, by_income))

    dollars = plan.price_cents // 100
    extra = _highest(
        lambda spared: passes(replace(plan, down_payment_cents=(dollars - spared) * 100)),
        0,
        dollars,
    )
    if extra is not None and extra < dollars:
        levers.append(Lever(LeverKind.BIGGER_DOWN_PAYMENT, (dollars - extra) * 100))

    kept = _highest(lambda debt: passes(replace(plan, debt_cents=debt)), 0, plan.debt_cents)
    if kept is not None:
        levers.append(Lever(LeverKind.LESS_DEBT, plan.debt_cents - kept))

    longer = replace(plan, amortization_years=30)
    if plan.amortization_years < 30 and passes(longer):
        levers.append(Lever(LeverKind.LONGER_LOAN))
    return levers
