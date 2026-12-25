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
    INCOME = "income"
    TRANSFERS = "transfers"


class CategorySource(StrEnum):
    USER = "user"
    RULE = "rule"
    AI = "ai"
    NONE = "none"


NOT_SPENDING = frozenset({Category.INCOME, Category.TRANSFERS})
SPENDING = tuple(c for c in Category if c not in NOT_SPENDING)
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
