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
    }
)

LABELS = {
    Category.HOUSING: "Housing",
    Category.GROCERIES: "Groceries",
    Category.DINING: "Eating out",
    Category.TRANSPORT: "Getting around",
    Category.UTILITIES: "Phone, internet and utilities",
    Category.INSURANCE: "Insurance",
    Category.HEALTH: "Health",
    Category.SUBSCRIPTIONS: "Subscriptions",
    Category.SHOPPING: "Shopping",
    Category.ENTERTAINMENT: "Fun",
    Category.PERSONAL: "Personal care",
    Category.EDUCATION: "Education",
    Category.TRAVEL: "Travel",
    Category.GIVING: "Gifts and donations",
    Category.FEES: "Bank fees and interest",
    Category.UNCATEGORIZED: "Not sorted yet",
    Category.INCOME: "Money in",
    Category.TRANSFERS: "Transfers and card payments",
}
