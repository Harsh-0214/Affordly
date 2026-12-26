"""Sort transactions by merchant. Order: the user's choice, a built-in rule, then unsorted."""

import re
import unicodedata
from collections.abc import Mapping

from affordly.domain.categories import Category, CategorySource

_PREFIXES = re.compile(
    r"^(POS |VISA DEBIT |DEBIT |CONTACTLESS |INTERAC |PURCHASE |RETAIL |"
    r"PRE-AUTHORIZED |PREAUTHORIZED |PAD |BILL PAYMENT |SQ ?\*|TST ?\*|PAYPAL ?\*|SP )+"
)
_NOISE = re.compile(r"(#\S*|\[NUMBER\]|[^A-Z0-9&.+'\- ])")
_PLACES = re.compile(
    r"\s(TORONTO|MONTREAL|VANCOUVER|CALGARY|EDMONTON|OTTAWA|MISSISSAUGA|WINNIPEG|HALIFAX|"
    r"BRAMPTON|HAMILTON|LONDON|MARKHAM|SURREY|BURNABY|LAVAL|REGINA|SASKATOON|VICTORIA|QUEBEC|"
    r"ON|QC|BC|AB|MB|SK|NS|NB|NL|PE|YT|NT|NU|CA|CAN|CANADA)\s*$"
)

# The first match wins, so specific names come before general ones.
RULES: tuple[tuple[Category, tuple[str, ...]], ...] = (
    # Names that hold a phone company's, or another shop's, name.
    (Category.DINING, ("TACO BELL", "UBER *EATS", "UBER* EATS", "UBER * EATS")),
    (
        Category.ENTERTAINMENT,
        ("ROGERS CENT", "ROGERS ARENA", "ROGERS PLACE", "BELL CENTRE", "STEAMGAMES"),
    ),
    (Category.TRAVEL, ("CAR RENT",)),
    (
        Category.INCOME,
        (
            "E-TRANSFER",
            "ETRANSFER",
            "E-TFR",
            "PAYROLL",
            "DIRECT DEPOSIT",
            "SALARY",
            "CANADA CHILD",
            "GST CREDIT",
            "CRA ",
            "EI CANADA",
        ),
    ),
    (
        Category.TRANSFERS,
        (
            "TRANSFER",
            "TFR-",
            "PAYMENT RECEIVED",
            "PAYMENT - THANK YOU",
            "PAYMENT THANK YOU",
            "PAIEMENT MERCI",
            "VISA PAYMENT",
            "MASTERCARD PAYMENT",
            "AMEX PAYMENT",
            "CREDIT CARD PAYMENT",
            "WEALTHSIMPLE",
            "QUESTRADE",
        ),
    ),
    (
        Category.FEES,
        (
            "SERVICE CHARGE",
            "MONTHLY FEE",
            "ACCOUNT FEE",
            "OVERDRAFT",
            "INTEREST CHARGE",
            "PURCHASE INTEREST",
            "ATM FEE",
            "NSF",
            "ANNUAL FEE",
            "FOREIGN CURRENCY",
        ),
    ),
    (
        Category.SUBSCRIPTIONS,
        (
            "NETFLIX",
            "SPOTIFY",
            "DISNEY PLUS",
            "DISNEY+",
            "CRAVE",
            "APPLE.COM/BILL",
            "APPLE.COM",
            "ICLOUD",
            "GOOGLE ONE",
            "GOOGLE STORAGE",
            "GOOGLE *CLOUD",
            "GOOGLE CLOUD",
            "YOUTUBE",
            "AMAZON PRIME",
            "PRIME VIDEO",
            "ADOBE",
            "MICROSOFT",
            "DROPBOX",
            "PATREON",
            "AUDIBLE",
            "NYTIMES",
            "GLOBE AND MAIL",
            "PLAYSTATION NETWORK",
            "XBOX",
            "NINTENDO",
            "OPENAI",
            "CHATGPT",
            "CLAUDE.AI",
        ),
    ),
    (
        Category.INSURANCE,
        (
            "INSURANCE",
            "INTACT",
            "AVIVA",
            "MANULIFE",
            "SUN LIFE",
            "SUNLIFE",
            "SONNET",
            "BELAIR",
            "ICBC",
            "DESJARDINS INS",
            "CANADA LIFE",
        ),
    ),
    (
        Category.UTILITIES,
        (
            "HYDRO",
            "ENBRIDGE",
            "FORTIS",
            "ENMAX",
            "EPCOR",
            "TORONTO WATER",
            "ROGERS",
            "BELL ",
            "BELL CANADA",
            "TELUS",
            "FIDO",
            "KOODO",
            "VIRGIN PLUS",
            "FREEDOM MOBILE",
            "PUBLIC MOBILE",
            "SHAW",
            "VIDEOTRON",
            "EASTLINK",
            "TEKSAVVY",
            "SASKTEL",
        ),
    ),
    (
        Category.HOUSING,
        (
            "RENT ",
            "MORTGAGE",
            "PROPERTY MGMT",
            "PROPERTY MANAGEMENT",
            "CONDO FEE",
            "PROPERTY TAX",
            "HOME DEPOT",
            "RONA",
            "LOWE'S",
            "HOME HARDWARE",
        ),
    ),
    (
        Category.DINING,
        (
            "TIM HORTONS",
            "STARBUCKS",
            "MCDONALD",
            "SUBWAY",
            "A&W",
            "WENDY",
            "BURGER",
            "PIZZA",
            "UBER EATS",
            "UBEREATS",
            "SKIPTHEDISHES",
            "SKIP THE DISHES",
            "DOORDASH",
            "SUSHI",
            "CAFE",
            "COFFEE",
            "RESTAURANT",
            "BISTRO",
            "PUB ",
            "GRILL",
            "KITCHEN",
            "SHAWARMA",
            "RAMEN",
            "SECOND CUP",
            "HARVEY'S",
            "POPEYES",
            "KFC",
            "BAKERY",
            "SWISS CHALET",
        ),
    ),
    (
        Category.TRANSPORT,
        (
            "PRESTO",
            "TTC",
            "TRANSLINK",
            "COMPASS",
            "OC TRANSPO",
            "STM ",
            "GO TRANSIT",
            "UBER",
            "LYFT",
            "ESSO",
            "SHELL",
            "PETRO-CANADA",
            "PETRO CANADA",
            "ULTRAMAR",
            "HUSKY",
            "PIONEER",
            "CANADIAN TIRE GAS",
            "PARKING",
            "IMPARK",
            "GREEN P",
            "VIA RAIL",
            "407 ETR",
            "BIKE SHARE",
            "METROLINX",
            "COSTCO GAS",
        ),
    ),
    (
        Category.GROCERIES,
        (
            "LOBLAWS",
            "NO FRILLS",
            "SOBEYS",
            "METRO",
            "FRESHCO",
            "FOOD BASICS",
            "REAL CANADIAN",
            "SUPERSTORE",
            "SAFEWAY",
            "SAVE-ON-FOODS",
            "SAVE ON FOODS",
            "LONGO",
            "FARM BOY",
            "WHOLE FOODS",
            "COSTCO",
            "T&T",
            "IGA",
            "PROVIGO",
            "MAXI",
            "ZEHRS",
            "FORTINOS",
            "FOODLAND",
            "INSTACART",
            "GROCER",
            "SUPERMARKET",
            "BULK BARN",
            "VOILA",
        ),
    ),
    (
        Category.HEALTH,
        (
            "SHOPPERS DRUG",
            "REXALL",
            "PHARMACY",
            "PHARMA",
            "JEAN COUTU",
            "LONDON DRUGS",
            "DENTAL",
            "DENTIST",
            "CLINIC",
            "PHYSIO",
            "OPTICAL",
            "OPTOMETR",
            "MEDICAL",
        ),
    ),
    (
        Category.TRAVEL,
        (
            "AIR CANADA",
            "WESTJET",
            "PORTER AIR",
            "FLAIR",
            "AIRBNB",
            "EXPEDIA",
            "BOOKING.COM",
            "HOTEL",
            "MARRIOTT",
            "HILTON",
            "AIR TRANSAT",
        ),
    ),
    (
        Category.ENTERTAINMENT,
        (
            "CINEPLEX",
            "TICKETMASTER",
            "STEAM",
            "THEATRE",
            "CINEMA",
            "LCBO",
            "BEER STORE",
            "SAQ",
            "MUSEUM",
            "BOWLING",
            "EVENTBRITE",
        ),
    ),
    (
        Category.PERSONAL,
        (
            "SEPHORA",
            "SALON",
            "BARBER",
            "SPA ",
            "GOODLIFE",
            "FIT4LESS",
            "ANYTIME FITNESS",
            "GYM",
            "YMCA",
            "YOGA",
        ),
    ),
    (
        Category.EDUCATION,
        ("UNIVERSITY", "COLLEGE", "TUITION", "OSAP", "NSLSC", "COURSERA", "UDEMY", "DAYCARE"),
    ),
    (
        Category.GIVING,
        ("RED CROSS", "UNITED WAY", "DONATION", "CANADAHELPS", "SICKKIDS", "GOFUNDME", "CHARITY"),
    ),
    (
        Category.SHOPPING,
        (
            "AMAZON",
            "AMZN",
            "WALMART",
            "CANADIAN TIRE",
            "BEST BUY",
            "IKEA",
            "DOLLARAMA",
            "WINNERS",
            "HOMESENSE",
            "MARSHALLS",
            "HUDSON'S BAY",
            "INDIGO",
            "CHAPTERS",
            "STAPLES",
            "UNIQLO",
            "ZARA",
            "H&M",
            "OLD NAVY",
            "SPORT CHEK",
            "APPLE STORE",
            "ETSY",
            "EBAY",
            "SIMONS",
            "GYMSHARK",
        ),
    ),
)

# Short names that also begin longer words: SHAW and SHAWARMA, RONA and RONALD.
_WHOLE_WORDS = frozenset(
    {
        "CRAVE",
        "FIDO",
        "GYM",
        "IGA",
        "INTACT",
        "MAXI",
        "NSF",
        "RONA",
        "SAQ",
        "SHAW",
        "SHELL",
        "STEAM",
    }
)


def _pattern(word: str) -> str:
    # A zero counts as a letter too, since some shops are printed as "0SHAWA".
    end = "(?![A-Z])" if word in _WHOLE_WORDS else ""
    return rf"(?<![A-Z0]){re.escape(word)}{end}"


_PATTERNS = tuple(
    (category, re.compile("|".join(_pattern(word) for word in words))) for category, words in RULES
)


# Money sent to a person could be rent, a gift or anything else, so we never guess.
_PERSON_TO_PERSON = re.compile(r"\bE-?(TRANSFER|TFR)|VIREMENT INTERAC")


# A payment that bounced comes back. It undoes money sent, so it is neither pay nor a refund.
_BOUNCED = re.compile(r"\bITEM RETURNED\b|\bRETURNED (ITEM|PAYMENT|CHEQUE)\b|\bNSF RETURN")


def _fold(text: str) -> str:
    """Upper case without accents, so "Métro" and "METRO" match."""
    decomposed = unicodedata.normalize("NFKD", text.upper())
    return " ".join("".join(ch for ch in decomposed if not unicodedata.combining(ch)).split())


def is_person_to_person(description: str) -> bool:
    return bool(_PERSON_TO_PERSON.search(_fold(description)))


def _is_code(word: str) -> bool:
    """Store and order numbers, such as "0217" or "2X4Y7", but not names such as "FIT4LESS"."""
    digits = sum(ch.isdigit() for ch in word)
    return digits > 1 or (digits == 1 and len(word) == 1)


def merchant_key(description: str) -> str:
    """A stable name for a merchant: "TIM HORTONS #1234 TORONTO ON" becomes "TIM HORTONS"."""
    text = _PREFIXES.sub("", _fold(description))
    text = " ".join(word for word in _NOISE.sub(" ", text).split() if not _is_code(word))
    while (shorter := _PLACES.sub("", text).strip()) and shorter != text:
        text = shorter
    text = text.lstrip("- ")
    return (text or _fold(description))[:80]


def categorize(
    description: str,
    amount_cents: int,
    remembered: Mapping[str, tuple[str, CategorySource]],
    *,
    is_card: bool = False,
) -> tuple[str, CategorySource]:
    known = remembered.get(merchant_key(description))
    if known is not None:
        return known
    if amount_cents < 0 and is_person_to_person(description):
        return Category.UNCATEGORIZED, CategorySource.NONE
    text = f"{_fold(description)} "
    if amount_cents > 0 and _BOUNCED.search(text):
        return Category.TRANSFERS, CategorySource.RULE
    for category, pattern in _PATTERNS:
        # Nobody is paid onto a credit card. Money in there is a refund or a payment.
        if category is Category.INCOME and (amount_cents < 0 or is_card):
            continue
        if pattern.search(text):
            return category, CategorySource.RULE
    if amount_cents > 0 and not is_card:
        return Category.INCOME, CategorySource.RULE
    return Category.UNCATEGORIZED, CategorySource.NONE
