"""Sort transactions by merchant.

Order: the person's choice, bank wording for fees, card payments and transfers, a built-in rule,
their choice for a shop with nearly the same name, then unsorted.
"""

import re
from collections.abc import Mapping

from affordly.domain.accounts import OWED, AccountKind
from affordly.domain.bank_words import (
    fold,
    is_card_payment,
    is_fee,
    is_move_wording,
    is_rent_to_a_person,
    may_name_a_person,
    names_a_card,
    needs_other_half,
)
from affordly.domain.bank_words import is_person_to_person as is_person_to_person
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

# Less common chains, and words that say what a small shop sells. Tried only after the names above.
MORE_RULES: tuple[tuple[Category, tuple[str, ...]], ...] = (
    (
        Category.SUBSCRIPTIONS,
        (
            "PARAMOUNT+",
            "PARAMOUNT PLUS",
            "DAZN",
            "TWITCH",
            "CANVA",
            "NOTION LABS",
            "GITHUB",
            "LINKEDIN",
            "DUOLINGO",
            "EXPRESSVPN",
            "NORDVPN",
            "GOOGLE PLAY",
            "SIRIUSXM",
            "SUBSTACK",
            "MIDJOURNEY",
            "CURSOR AI",
            "ANTHROPIC",
            "SQUARESPACE",
            "GODADDY",
            "NAMECHEAP",
        ),
    ),
    (
        Category.INSURANCE,
        (
            "WAWANESA",
            "CO-OPERATORS",
            "COOPERATORS",
            "TD INS",
            "RBC INS",
            "ALLSTATE",
            "ECONOMICAL",
            "BLUE CROSS",
            "GREEN SHIELD",
        ),
    ),
    (
        Category.UTILITIES,
        (
            "CHATR",
            "LUCKY MOBILE",
            "FIZZ",
            "COGECO",
            "OXIO",
            "DISTRIBUTEL",
            "SASKPOWER",
            "SASKENERGY",
            "ATCO",
            "DIRECT ENERGY",
            "RELIANCE HOME",
            "ENERCARE",
            "UNION GAS",
            "ALECTRA",
            "TERASEN",
            "WASTE MANAGEMENT",
        ),
    ),
    (
        Category.DINING,
        (
            "CHIPOTLE",
            "DOMINO'S",
            "DOMINOS",
            "PAPA JOHN",
            "LITTLE CAESARS",
            "FIVE GUYS",
            "DAIRY QUEEN",
            "DQ GRILL",
            "MARY BROWN",
            "NANDO",
            "OSMOW",
            "FRESHII",
            "MUCHO BURRITO",
            "QUESADA",
            "BOOSTER JUICE",
            "JUGO JUICE",
            "DAVIDSTEA",
            "BALZAC",
            "BLENZ",
            "THE KEG",
            "MONTANA'S",
            "KELSEY",
            "JACK ASTOR",
            "EAST SIDE MARIO",
            "BOSTON PIZZA",
            "CACTUS CLUB",
            "EARLS",
            "JOEY ",
            "MOXIES",
            "MILESTONES",
            "DENNY'S",
            "IHOP",
            "CORA ",
            "PANERA",
            "PRET A",
            "KRISPY",
            "CHATIME",
            "GONG CHA",
            "COCO FRESH",
            "THE ALLEY",
            "BUBBLE TEA",
            "PHO ",
            "NOODLE",
            "DUMPLING",
            "TANDOORI",
            "CURRY",
            "BIRYANI",
            "TAQUERIA",
            "TACO",
            "BURRITO",
            "BBQ",
            "STEAKHOUSE",
            "EATERY",
            "DINER",
            "GELATO",
            "ICE CREAM",
            "DONUT",
            "BAGEL",
            "PATISSERIE",
            "BOULANGERIE",
            "BREWERY",
            "BREWING",
            "TAVERN",
            "SPORTS BAR",
            "WINE BAR",
            "CATERING",
        ),
    ),
    (
        Category.TRANSPORT,
        (
            "CHEVRON",
            "MOBIL ",
            "IRVING OIL",
            "CIRCLE K",
            "COUCHE-TARD",
            "FAS GAS",
            "CO-OP GAS",
            "TESLA SUPERCHARGER",
            "FLO CHARGE",
            "CHARGEPOINT",
            "ELECTRIFY CANADA",
            "GAS STATION",
            "CAR WASH",
            "PARKPLUS",
            "PAYBYPHONE",
            "HONK",
            "INDIGO PARK",
            "PRECISE PARK",
            "BC TRANSIT",
            "BC FERRIES",
            "UP EXPRESS",
            "MIWAY",
            "YRT",
            "EXO ",
            "ARTM",
            "BIXI",
            "MOBI BY",
            "LIME RIDE",
            "BIRD CANADA",
            "EVO CAR",
            "COMMUNAUTO",
            "ZIPCAR",
            "MR LUBE",
            "JIFFY LUBE",
            "MIDAS",
            "FOUNTAIN TIRE",
            "KAL TIRE",
            "SERVICE ONTARIO",
            "SERVICEONTARIO",
            "TAXI",
            "BECK CAB",
        ),
    ),
    (
        Category.GROCERIES,
        (
            "GIANT TIGER",
            "M&M FOOD",
            "NATIONS FRESH",
            "NATIONS EXPERIENCE",
            "H MART",
            "H-MART",
            "GALLERIA",
            "OCEANS FRESH",
            "FRESH ST",
            "THRIFTY FOODS",
            "QUALITY FOODS",
            "CO-OP FOOD",
            "CALGARY CO-OP",
            "VALUMART",
            "VALU-MART",
            "INDEPENDENT GROC",
            "YOUR INDEPENDENT",
            "WHOLESALE CLUB",
            "SUPER C",
            "ADONIS",
            "RABBA",
            "PUSATERI",
            "BUTCHER",
            "FARMERS MARKET",
            "FRUIT MARKET",
            "HELLOFRESH",
            "HELLO FRESH",
            "GOODFOOD",
            "CHEFS PLATE",
            "CHEF'S PLATE",
            "7-ELEVEN",
            "7 ELEVEN",
            "FOOD MART",
        ),
    ),
    (
        Category.HEALTH,
        (
            "PHARMASAVE",
            "GUARDIAN ",
            "UNIPRIX",
            "BRUNET",
            "FAMILIPRIX",
            "IDA ",
            "LIFELABS",
            "DYNACARE",
            "CHIRO",
            "MASSAGE",
            "RMT ",
            "ORTHO",
            "EYE CARE",
            "EYECARE",
            "CLEARLY",
            "SPECSAVERS",
            "LENSCRAFTERS",
            "HOSPITAL",
            "THERAPY",
            "PSYCHOLOG",
            "COUNSELLING",
            "DERMATOLOG",
            "VETERINAR",
            "ANIMAL HOSPITAL",
        ),
    ),
    (
        Category.TRAVEL,
        (
            "HOTELS.COM",
            "TRIVAGO",
            "VRBO",
            "HOSTEL",
            "INN & SUITES",
            "MOTEL",
            "BEST WESTERN",
            "HOLIDAY INN",
            "FAIRMONT",
            "SUNWING",
            "SWOOP",
            "DELTA AIR",
            "UNITED AIR",
            "AMERICAN AIR",
            "LUFTHANSA",
            "BRITISH AIR",
            "AIR FRANCE",
            "EMIRATES",
            "TURO",
            "HERTZ",
            "AVIS",
            "ENTERPRISE RENT",
            "BUDGET RENT",
            "FLIGHTHUB",
            "KAYAK",
            "PARKS CANADA",
            "ONTARIO PARKS",
        ),
    ),
    (
        Category.ENTERTAINMENT,
        (
            "LANDMARK CIN",
            "IMAX",
            "NSLC",
            "ANBL",
            "BC LIQUOR",
            "LIQUOR",
            "WINE RACK",
            "WINE SHOP",
            "STUBHUB",
            "SEATGEEK",
            "LIVE NATION",
            "SCOTIABANK ARENA",
            "AQUARIUM",
            "ZOO",
            "GOLF",
            "SKI ",
            "ARCADE",
            "DAVE & BUSTER",
            "ESCAPE ROOM",
            "EPIC GAMES",
            "RIOT GAMES",
            "OLG ",
            "LOTTO",
            "CASINO",
            "PROLINE",
            "CANNABIS",
            "TOKYO SMOKE",
        ),
    ),
    (
        Category.PERSONAL,
        (
            "PLANET FITNESS",
            "LA FITNESS",
            "EQUINOX",
            "ORANGETHEORY",
            "CROSSFIT",
            "F45",
            "PILATES",
            "FITNESS",
            "HAIR",
            "NAILS",
            "LASER",
            "COSMETIC",
            "BODY SHOP",
            "LUSH",
            "BATH & BODY",
            "TANNING",
            "WAXING",
            "DRY CLEAN",
            "LAUNDR",
        ),
    ),
    (
        Category.EDUCATION,
        (
            "SKILLSHARE",
            "UDACITY",
            "CHEGG",
            "SCHOOL",
            "ACADEMY",
            "CHILDCARE",
            "CHILD CARE",
            "MONTESSORI",
            "KUMON",
            "DRIVING LESSON",
        ),
    ),
    (
        Category.GIVING,
        (
            "PLAN CANADA",
            "WORLD VISION",
            "UNICEF",
            "SALVATION ARMY",
            "DAILY BREAD",
            "FOOD BANK",
            "CHURCH",
            "MOSQUE",
            "TEMPLE",
            "GURDWARA",
            "SYNAGOGUE",
            "FLORIST",
            "FLOWERS",
        ),
    ),
    (
        Category.SHOPPING,
        (
            "SHEIN",
            "TEMU",
            "ALIEXPRESS",
            "WAYFAIR",
            "STRUCTUBE",
            "MICHAELS",
            "DOLLAR TREE",
            "DOLLAR STORE",
            "VALUE VILLAGE",
            "THE SOURCE",
            "MEMORY EXPRESS",
            "CANADA COMPUTERS",
            "NEWEGG",
            "GAMESTOP",
            "EB GAMES",
            "TOYS R",
            "MASTERMIND",
            "LULULEMON",
            "ARITZIA",
            "ROOTS",
            "GAP ",
            "BANANA REPUBLIC",
            "NIKE",
            "ADIDAS",
            "FOOT LOCKER",
            "ALDO",
            "CALL IT SPRING",
            "SOFTMOC",
            "MARK'S",
            "MEC ",
            "MOUNTAIN EQUIPMENT",
            "DECATHLON",
            "ATMOSPHERE",
            "NORDSTROM",
            "HOLT RENFREW",
            "SAKS",
            "MUJI",
            "MINISO",
            "BOOKSTORE",
            "BOOKS",
            "PETSMART",
            "PETCO",
            "PET VALU",
            "REN'S PETS",
            "GLOBAL PET",
            "PRINCESS AUTO",
            "LEE VALLEY",
            "CANADA POST",
            "UPS STORE",
            "FEDEX",
        ),
    ),
    (
        Category.FEES,
        (
            "OVERLIMIT",
            "OVER LIMIT",
            "CASH ADVANCE FEE",
            "LATE FEE",
            "LATE PAYMENT",
            "DORMANT",
            "WIRE FEE",
            "STOP PAYMENT FEE",
            "E-TFR FEE",
            "INTEREST ADJ",
        ),
    ),
    (
        Category.HOUSING,
        (
            "RENTAL",
            "LANDLORD",
            "STRATA",
            "CONDO CORP",
            "KIJIJI RENT",
            "STORAGE",
            "PLUMBING",
            "LOCKSMITH",
            "HVAC",
        ),
    ),
)

# A shorter shared name could belong to anyone.
MIN_SIMILAR_LETTERS = 6

# Short names that also begin longer words: SHAW and SHAWARMA, RONA and RONALD.
_WHOLE_WORDS = frozenset(
    {
        "ALDO",
        "ATCO",
        "AVIS",
        "BBQ",
        "CRAVE",
        "CURRY",
        "DAZN",
        "DINER",
        "EARLS",
        "FIDO",
        "FIZZ",
        "FITNESS",
        "GOLF",
        "HAIR",
        "HERTZ",
        "HONK",
        "IMAX",
        "LASER",
        "LUSH",
        "MIDAS",
        "NIKE",
        "ORTHO",
        "ROOTS",
        "SAKS",
        "STORAGE",
        "TACO",
        "TAXI",
        "TEMPLE",
        "TEMU",
        "TURO",
        "YRT",
        "ZOO",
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
    (category, re.compile("|".join(_pattern(word) for word in words)))
    for category, words in (*RULES, *MORE_RULES)
)


# A payment that bounced comes back. It undoes money sent, so it is neither pay nor a refund.
_BOUNCED = re.compile(r"\bITEM RETURNED\b|\bRETURNED (ITEM|PAYMENT|CHEQUE)\b|\bNSF RETURN")


def _is_code(word: str) -> bool:
    """Store and order numbers, such as "0217" or "2X4Y7", but not names such as "FIT4LESS"."""
    digits = sum(ch.isdigit() for ch in word)
    return digits > 1 or (digits == 1 and len(word) == 1)


def merchant_key(description: str) -> str:
    """A stable name for a merchant: "TIM HORTONS #1234 TORONTO ON" becomes "TIM HORTONS"."""
    text = _PREFIXES.sub("", fold(description))
    text = " ".join(word for word in _NOISE.sub(" ", text).split() if not _is_code(word))
    while (shorter := _PLACES.sub("", text).strip()) and shorter != text:
        text = shorter
    text = text.lstrip("- ")
    return (text or fold(description))[:80]


def known_shop(description: str) -> bool:
    """Whether the built-in words place this as something bought, or a charge."""
    text = f"{fold(description)} "
    return any(
        pattern.search(text) for category, pattern in _PATTERNS if category is not Category.INCOME
    )


def pays_own_card(description: str, amount_cents: int, kind: AccountKind) -> bool:
    """A payment of the person's own card. "SPA PAYMENT" onto a card is money back from a shop."""
    on_card = kind in OWED
    if not is_card_payment(description, amount_cents, on_card=on_card):
        return False
    return (
        kind is not AccountKind.CREDIT_CARD
        or names_a_card(description)
        or not known_shop(description)
    )


def similar_choice(
    merchant: str, remembered: Mapping[str, tuple[str, CategorySource]]
) -> tuple[str, CategorySource] | None:
    """What the person chose for the same shop under a longer or shorter name.

    "KESTREL & CO" also settles "KESTREL & CO QUEEN ST W". Only whole words count, and a single
    short word is too common to go by. The closest name wins.
    """
    if may_name_a_person(merchant):
        return None
    best: tuple[int, tuple[str, CategorySource]] | None = None
    for known, choice in remembered.items():
        shorter, longer = sorted((known, merchant), key=len)
        if len(shorter) < MIN_SIMILAR_LETTERS or not f"{longer} ".startswith(f"{shorter} "):
            continue
        if may_name_a_person(known):
            continue
        if best is None or len(shorter) > best[0]:
            best = (len(shorter), choice)
    return best[1] if best else None


def categorize(
    description: str,
    amount_cents: int,
    remembered: Mapping[str, tuple[str, CategorySource]],
    *,
    ai_shops: Mapping[str, str] | None = None,
    kind: AccountKind = AccountKind.CHEQUING,
) -> tuple[str, CategorySource]:
    """What one row looks like on its own. An answer from the AI is only used when words fail."""
    is_card = kind in OWED
    known = remembered.get(merchant_key(description))
    if known is not None:
        return known
    if is_fee(description, amount_cents):
        return Category.FEES, CategorySource.RULE
    if is_person_to_person(description):
        if amount_cents > 0 and not is_card:
            return Category.INCOME, CategorySource.RULE
        if amount_cents < 0 and is_rent_to_a_person(description):
            return Category.HOUSING, CategorySource.RULE
        return Category.UNCATEGORIZED, CategorySource.NONE
    text = f"{fold(description)} "
    if amount_cents > 0 and _BOUNCED.search(text):
        return Category.TRANSFERS, CategorySource.RULE
    # Before the shops, or paying a store's own card would look like shopping there.
    if pays_own_card(description, amount_cents, kind) or (
        is_move_wording(description, amount_cents, on_card=kind is AccountKind.CREDIT_CARD)
        and not needs_other_half(description)
    ):
        return Category.TRANSFERS, CategorySource.RULE
    for category, pattern in _PATTERNS:
        # Nobody is paid onto a credit card. Money in there is a refund or a payment.
        if category is Category.INCOME and (amount_cents < 0 or is_card):
            continue
        if pattern.search(text):
            return category, CategorySource.RULE
    if alike := similar_choice(merchant_key(description), remembered):
        return alike
    if ai_shops and (guess := ai_shops.get(merchant_key(description))):
        return guess, CategorySource.AI
    if amount_cents > 0 and not is_card:
        return Category.INCOME, CategorySource.RULE
    return Category.UNCATEGORIZED, CategorySource.NONE
