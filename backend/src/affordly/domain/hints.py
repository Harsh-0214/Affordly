"""Guesses for shops the sorter did not know. They are only ever offered, never saved by us.

The words here are too loose to sort by on their own: a "HOUSE OF" may sell noodles or lamps.
"""

import re
from collections import Counter
from collections.abc import Collection, Iterable, Sequence
from dataclasses import dataclass
from datetime import date
from itertools import pairwise

from affordly.domain.bank_words import fold, is_person_to_person
from affordly.domain.categories import Category

RENT_CENTS = 40_000
RENT_TIMES = 3
RENT_DAYS = range(26, 37)
WORD_LETTERS = 5
WORD_SHOPS = 3
MOST_WORDS = 3

_HINTS = tuple(
    (category, re.compile(rf"\b({words})\b"))
    for category, words in (
        (Category.HOUSING, r"PROPERT(Y|IES)|REALTY|APARTMENTS?|APTS?|LANDLORD|TENANTS?|CONDOS?"),
        (
            Category.HEALTH,
            r"CLINI(C|QUE)|DENTAL|DENTISTS?|PHYSIO\w*|MEDICAL|OPTICAL|OPTOMETR\w*|MASSAGE|"
            r"WELLNESS|DR",
        ),
        (Category.PERSONAL, r"HAIR|NAILS?|SPA|BEAUTY|LASHES|BROWS?|TATTOOS?|CUTS"),
        (Category.EDUCATION, r"SCHOOL|ECOLE|ACADEMY|TUTOR\w*|LESSONS?|COURSES?"),
        (Category.GIVING, r"CHURCH|MOSQUE|TEMPLE|GURDWARA|FOUNDATION|FLORISTS?|FLOWERS"),
        (
            Category.TRANSPORT,
            r"GARAGE|AUTO|MOTORS?|TIRES?|TAXI|CABS?|LIMO|PARK(ING)?|FUEL|PETRO\w*|CAR WASH",
        ),
        (Category.TRAVEL, r"HOTEL|MOTEL|INN|HOSTEL|RESORT|LODGE|TOURS?|AIR"),
        (
            Category.DINING,
            r"HUT|KABOB|KEBAB|KITCHEN|EATERY|BISTRO|DINER|CAFE|COFFEE|TEA|BAKERY|BAKE ?SHOP|BAR|"
            r"PUB|TAVERN|BREWERY|BREWING|NOODLES?|DUMPLINGS?|CURRY|TACOS?|WINGS|CHICKEN|BURGERS?|"
            r"FISH|SEAFOOD|DESSERTS?|GELATO|JUICE|DELI|RESTO|LOUNGE|HOUSE OF|WOK|BBQ|SUBS",
        ),
        (
            Category.GROCERIES,
            r"FOODS?|FRUITS?|PRODUCE|FARMS?|BUTCHERS?|MEATS?|HALAL|GROCER\w*|SUPER ?MARKET|"
            r"MARKET|MART|VARIETY",
        ),
        (
            Category.ENTERTAINMENT,
            r"GAMES?|GAMING|ARCADE|BOWL\w*|CLUB|THEATRE|THEATER|MUSEUM|GALLERY|GOLF|STUDIOS?|"
            r"TICKETS?|EVENTS?",
        ),
        (
            Category.SHOPPING,
            r"SHOP|STORES?|BOUTIQUE|OUTLET|BOOKS?|SHOES?|CLOTHING|FASHION|JEWEL\w*|FURNITURE|"
            r"HARDWARE|ELECTRONICS|GIFTS?|TOYS?|SUPPLY|DECOR",
        ),
    )
)

# Words that many shops share by accident, or that the bank wrote.
_COMMON = re.compile(
    r"E?TRANSFERT?|INTERAC|VIREMENTS?|PURCHASE|ACHAT|PAYMENTS?|PAIEMENT|DEBIT|CREDIT|CHEQUE|"
    r"CHEQUING|SAVINGS?|WITHDRAWAL|DEPOSIT|ONLINE|MOBILE|INTERNET|CONTACTLESS|AUTHORIZED|"
    r"PREAUTHORIZED|NUMBER|STORES?|SHOPS?|MARKET|CENTRE|CENTER|STREET|PLAZA|CANADA|CANADIAN|"
    r"INTERNATIONAL|SERVICES?|GROUP|FOODS?|HOUSE|COFFEE|KITCHEN|RESTAURANT|PIZZA|"
    r"TORONTO|MONTREAL|VANCOUVER|CALGARY|EDMONTON|OTTAWA|MISSISSAUGA|WINNIPEG|HALIFAX|BRAMPTON|"
    r"HAMILTON|LONDON|MARKHAM|SURREY|BURNABY|LAVAL|REGINA|SASKATOON|VICTORIA|QUEBEC|ONTARIO|"
    r"SCARBOROUGH|ETOBICOKE|OAKVILLE|VAUGHAN|RICHMOND|KITCHENER|WATERLOO|GUELPH|WINDSOR|"
    r"NORTH|SOUTH|SQUARE|PAYPAL"
)
_WORDS = re.compile(r"[A-Z]+")


@dataclass(frozen=True)
class Bought:
    posted_on: date
    amount_cents: int


@dataclass(frozen=True)
class SharedWord:
    """A word that several shops say, so one rule could sort them all."""

    text: str
    shops: int


def _looks_like_rent(bought: Sequence[Bought]) -> bool:
    """The same large amount, once a month."""
    amounts = {item.amount_cents for item in bought}
    if len(bought) < RENT_TIMES or len(amounts) != 1 or min(amounts) > -RENT_CENTS:
        return False
    days = sorted(item.posted_on for item in bought)
    return all((later - earlier).days in RENT_DAYS for earlier, later in pairwise(days))


def suggest_category(description: str, bought: Sequence[Bought]) -> Category | None:
    """Our best guess at what an unknown shop is, for the person to accept or ignore."""
    if _looks_like_rent(bought):
        return Category.HOUSING
    # A name says nothing about what the money was for.
    if is_person_to_person(description):
        return None
    text = fold(description)
    return next((category for category, words in _HINTS if words.search(text)), None)


def shared_words(descriptions: Iterable[str], ruled: Collection[str] = ()) -> list[SharedWord]:
    """Words worth a rule, such as "paydirect" in front of many different names. Most shops first.

    Expects one description for each shop. `ruled` holds the text of the rules they already have:
    whatever those left alone was left alone on purpose.
    """
    said = [frozenset(_WORDS.findall(fold(description))) for description in descriptions]
    already = [fold(text) for text in ruled]
    counts = Counter(
        word
        for words in said
        for word in words
        if len(word) >= WORD_LETTERS
        and not _COMMON.fullmatch(word)
        and not any(word in text or text in word for text in already)
    )
    found: list[SharedWord] = []
    covered: list[set[int]] = []
    for word, shops in sorted(counts.items(), key=lambda item: (-item[1], item[0])):
        if shops < WORD_SHOPS or len(found) == MOST_WORDS:
            break
        places = {place for place, words in enumerate(said) if word in words}
        # Two words that always come together need only one rule.
        if any(places <= earlier for earlier in covered):
            continue
        covered.append(places)
        found.append(SharedWord(word.lower(), shops))
    return found
