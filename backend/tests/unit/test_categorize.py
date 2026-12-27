import pytest

from affordly.domain.accounts import AccountKind
from affordly.domain.categories import Category, CategorySource
from affordly.domain.categorize import categorize, merchant_key

CARD = AccountKind.CREDIT_CARD


@pytest.mark.parametrize(
    ("description", "category"),
    [
        ("TIM HORTONS #1234 TORONTO ON", Category.DINING),
        ("UBER EATS", Category.DINING),
        ("UBER *TRIP", Category.TRANSPORT),
        ("METRO 123 TORONTO", Category.GROCERIES),
        ("METROLINX", Category.TRANSPORT),
        ("PUBLIC MOBILE", Category.UTILITIES),
        ("AMAZON PRIME", Category.SUBSCRIPTIONS),
        ("AMAZON.CA", Category.SHOPPING),
        ("CRAVE", Category.SUBSCRIPTIONS),
        ("VISA PAYMENT", Category.TRANSFERS),
        ("KESTREL & CO", Category.UNCATEGORIZED),
        ("APARTMENT RENT", Category.HOUSING),
        ("OSMOW'S SHAWARMA", Category.DINING),
        ("MCDONALD'S 0SHAWA", Category.DINING),
        ("KFC TACO BELL", Category.DINING),
        ("UBER *EATS", Category.DINING),
        ("SHAW CABLE", Category.UTILITIES),
        ("BELL CANADA", Category.UTILITIES),
        ("JAYS SHOP ROGERS CENT", Category.ENTERTAINMENT),
        ("RONALD'S BARBER", Category.PERSONAL),
        ("GOOGLE *CLOUD NSFABC", Category.SUBSCRIPTIONS),
        ("KESTREL NSFABC", Category.UNCATEGORIZED),
        ("NSF ITEM FEE", Category.FEES),
    ],
)
def test_built_in_rules(description: str, category: Category) -> None:
    assert categorize(description, -1000, {})[0] is category


def test_money_sent_to_a_person_is_never_guessed() -> None:
    assert categorize("INTERAC E-TRANSFER SAM", -90000, {}) == (
        Category.UNCATEGORIZED,
        CategorySource.NONE,
    )
    assert categorize("INTERAC E-TRANSFER SAM", 90000, {})[0] is Category.INCOME


def test_a_bounced_payment_coming_back_is_not_a_refund_or_pay() -> None:
    assert categorize("Item returned NSF", 65000, {})[0] is Category.TRANSFERS
    assert categorize("RETURNED ITEM FEE NSF", -4800, {})[0] is Category.FEES


def test_refunds_stay_with_their_merchant_and_unknown_deposits_are_money_in() -> None:
    assert categorize("WINNERS #221", 3499, {})[0] is Category.SHOPPING
    assert categorize("MYSTERY LTD", 5000, {})[0] is Category.INCOME


def test_money_onto_a_card_is_never_pay() -> None:
    assert categorize("MYSTERY LTD", 5000, {}, kind=CARD)[0] is Category.UNCATEGORIZED
    assert categorize("PAYMENT RECEIVED", 5000, {}, kind=CARD)[0] is Category.TRANSFERS


def test_a_remembered_choice_beats_the_built_in_rule() -> None:
    remembered = {"TIM HORTONS": (Category.GIVING, CategorySource.USER)}
    assert categorize("TIM HORTONS #9 OTTAWA ON", -300, remembered) == (
        Category.GIVING,
        CategorySource.USER,
    )


@pytest.mark.parametrize(
    ("description", "key"),
    [
        ("TIM HORTONS #1234 TORONTO ON", "TIM HORTONS"),
        ("Tim Hortons 0217 OTTAWA ON CA", "TIM HORTONS"),
        ("SQ *KESTREL & CO", "KESTREL & CO"),
        ("AMAZON.CA", "AMAZON.CA"),
        ("FIT4LESS TORONTO ON", "FIT4LESS"),
        ("AMZN MKTP CA*2X4Y7", "AMZN MKTP"),
        ("7-ELEVEN 3321", "7-ELEVEN"),
        ("12345", "12345"),
        ("Contactless Interac purchase - 2476 TIM HORTONS #12", "TIM HORTONS"),
    ],
)
def test_merchant_key_ignores_store_numbers_and_places(description: str, key: str) -> None:
    assert merchant_key(description) == key


@pytest.mark.parametrize(
    ("description", "category"),
    [
        ("CHIPOTLE 2231 TORONTO ON", Category.DINING),
        ("PHO HUNG RESTAURANT", Category.DINING),
        ("CIRCLE K #4410", Category.TRANSPORT),
        ("HAIRSPRAY THE MUSICAL", Category.UNCATEGORIZED),
        ("LULULEMON ATHLETICA", Category.SHOPPING),
        ("INDIGO PARK CANADA", Category.SHOPPING),
        ("BOWMANVILLE ZOO", Category.ENTERTAINMENT),
    ],
)
def test_less_common_shops(description: str, category: Category) -> None:
    assert categorize(description, -1000, {})[0] is category


def test_a_choice_carries_over_to_nearly_the_same_name() -> None:
    chosen = {"KESTREL & CO": (Category.GIVING, CategorySource.USER)}
    assert categorize("KESTREL & CO QUEEN ST W", -100, chosen)[0] is Category.GIVING
    assert categorize("KESTREL & COMPANY", -100, chosen)[0] is Category.UNCATEGORIZED
    short = {"ACE": (Category.GIVING, CategorySource.USER)}
    assert categorize("ACE UNKNOWN PLACE", -100, short)[0] is Category.UNCATEGORIZED
    person = {"INTERAC E-TRANSFER": (Category.HOUSING, CategorySource.USER)}
    assert categorize("INTERAC E-TRANSFER SAM", -100, person)[0] is Category.UNCATEGORIZED


@pytest.mark.parametrize(
    ("description", "category"),
    [
        ("E-TRANSFER RENT M SINGH", Category.HOUSING),
        ("INTERAC E-TRANSFER A SMITH MARCH RENT", Category.HOUSING),
        ("E-TRANSFER RENT A SMITH", Category.HOUSING),
        ("VIREMENT INTERAC LOYER", Category.HOUSING),
        ("E-TRANSFER RENT A CAR", Category.UNCATEGORIZED),
        ("E-TRANSFER CAR RENT", Category.UNCATEGORIZED),
        ("E-TRANSFER BRENT", Category.UNCATEGORIZED),
    ],
)
def test_an_e_transfer_that_says_rent_is_rent(description: str, category: Category) -> None:
    assert categorize(description, -95_000, {})[0] is category
    # A roommate paying their share is money in.
    assert categorize(description, 95_000, {})[0] is Category.INCOME
