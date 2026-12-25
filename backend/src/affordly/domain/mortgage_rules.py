"""Typed access to mortgage_rules.json, the only place Canadian mortgage rules are kept."""

import json
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from importlib.resources import files


@dataclass(frozen=True)
class RuleInfo:
    title: str
    summary: str
    status: str
    sources: tuple[str, ...]


@dataclass(frozen=True)
class UpcomingChange:
    date: date
    summary: str
    source: str


@dataclass(frozen=True)
class PremiumTier:
    up_to_loan_share: Decimal
    rate: Decimal


@dataclass(frozen=True)
class MortgageRules:
    version: str
    last_verified: date
    how_verified: str
    info: tuple[RuleInfo, ...]
    upcoming: tuple[UpcomingChange, ...]

    first_tier_cents: int
    first_tier_rate: Decimal
    second_tier_rate: Decimal
    insured_price_limit_cents: int
    uninsured_rate: Decimal
    premium_tiers: tuple[PremiumTier, ...]
    surcharge_over_years: int
    surcharge_rate: Decimal
    premium_sales_tax: dict[str, Decimal]
    insured_years: int
    insured_first_home_or_new_years: int
    housing_share: Decimal
    total_debt_share: Decimal
    condo_fee_share: Decimal
    stress_added: Decimal
    stress_floor: Decimal
    closing_low: Decimal
    closing_high: Decimal


def load_rules() -> MortgageRules:
    data = json.loads(files("affordly.domain").joinpath("mortgage_rules.json").read_text("utf-8"))
    rules = data["rules"]
    value = {name: rule["value"] for name, rule in rules.items()}
    down, loan = value["minimum_down_payment"], value["longest_loan"]
    limits, stress = value["debt_limits"], value["stress_test"]
    return MortgageRules(
        version=data["version"],
        last_verified=date.fromisoformat(data["last_verified"]),
        how_verified=data["how_verified"],
        info=tuple(
            RuleInfo(r["title"], r["summary"], r["status"], tuple(r["sources"]))
            for r in rules.values()
        ),
        upcoming=tuple(
            UpcomingChange(date.fromisoformat(u["date"]), u["summary"], u["source"])
            for u in data["upcoming"]
        ),
        first_tier_cents=down["first_tier_cents"],
        first_tier_rate=Decimal(down["first_tier_rate"]),
        second_tier_rate=Decimal(down["second_tier_rate"]),
        insured_price_limit_cents=down["insured_price_limit_cents"],
        uninsured_rate=Decimal(down["uninsured_rate"]),
        premium_tiers=tuple(
            PremiumTier(Decimal(t["up_to_loan_share"]), Decimal(t["rate"]))
            for t in value["insurance_premiums"]
        ),
        surcharge_over_years=value["long_loan_surcharge"]["over_years"],
        surcharge_rate=Decimal(value["long_loan_surcharge"]["rate"]),
        premium_sales_tax={k: Decimal(v) for k, v in value["premium_sales_tax"].items()},
        insured_years=loan["insured_years"],
        insured_first_home_or_new_years=loan["insured_first_home_or_new_years"],
        housing_share=Decimal(limits["housing"]),
        total_debt_share=Decimal(limits["total"]),
        condo_fee_share=Decimal(limits["condo_fee_share"]),
        stress_added=Decimal(stress["added"]),
        stress_floor=Decimal(stress["floor"]),
        closing_low=Decimal(value["closing_costs"]["low"]),
        closing_high=Decimal(value["closing_costs"]["high"]),
    )


RULES = load_rules()
