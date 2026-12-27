"""What money was for. People can add their own categories beside the built-in ones.

A built-in category is a `Category`. One that a person made is a key such as `own_1f2e...`, so
everything that adds up spending accepts any string.
"""

from dataclasses import dataclass
from enum import StrEnum


class Category(StrEnum):
    HOUSING = "housing"
    GROCERIES = "groceries"
    DINING = "dining"
    TRANSPORT = "transport"
    UTILITIES = "utilities"
    INSURANCE = "insurance"
    HEALTH = "health"
    SUBSCRIPTIONS = "subscriptions"
    SHOPPING = "shopping"
    ENTERTAINMENT = "entertainment"
    PERSONAL = "personal"
    EDUCATION = "education"
    TRAVEL = "travel"
    GIVING = "giving"
    FEES = "fees"
    UNCATEGORIZED = "uncategorized"
    PAY = "pay"
    INCOME = "income"
    TRANSFERS = "transfers"


class CategorySource(StrEnum):
    """Where a category came from, strongest first."""

    HAND = "hand"
    """Set on this very row. Nothing automatic ever changes it."""
    TEXT = "text"
    """One of the person's own rules, such as anything that says "paydirect"."""
    USER = "user"
    """The person's answer for the whole shop."""
    MOVE = "move"
    """Matched with the other half in another of their accounts."""
    RULE = "rule"
    AI = "ai"
    NONE = "none"


OWN_KEY_PATTERN = r"^own_[0-9a-f]{16}$"


@dataclass(frozen=True)
class OwnCategory:
    key: str
    name: str
    is_need: bool


MONEY_IN = frozenset({Category.PAY, Category.INCOME})
NOT_SPENDING = MONEY_IN | {Category.TRANSFERS}
ESSENTIAL = frozenset(
    {
        Category.HOUSING,
        Category.GROCERIES,
        Category.TRANSPORT,
        Category.UTILITIES,
        Category.INSURANCE,
        Category.HEALTH,
        Category.EDUCATION,
        # It may well be rent, so treat it as essential until the person says otherwise.
        Category.UNCATEGORIZED,
    }
)


def is_about_deposits(category: str, amount_cents: int) -> bool:
    """Whether an answer for this row says nothing about what the person buys at the same shop.

    Someone paid by a café also has coffee there. A refund that goes back to eating out is
    different: that is an answer for the purchases too.
    """
    return amount_cents > 0 and category in MONEY_IN
