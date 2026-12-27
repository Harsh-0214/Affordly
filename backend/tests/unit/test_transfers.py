from datetime import date, timedelta

import pytest

from affordly.domain.accounts import AccountKind
from affordly.domain.bank_words import (
    is_card_payment,
    is_fee,
    is_move_wording,
    is_person_to_person,
    may_name_a_person,
)
from affordly.domain.categories import Category, CategorySource
from affordly.domain.categorize import categorize, merchant_key
from affordly.domain.drafts import check_choices
from affordly.domain.sorting import decide
from affordly.domain.sorting_types import Row
from affordly.domain.transfers import find_moves, pair_moves

CHEQUING, SAVINGS, CARD, LOAN = (
    AccountKind.CHEQUING,
    AccountKind.SAVINGS,
    AccountKind.CREDIT_CARD,
    AccountKind.LOAN,
)


def row(
    key: str,
    kind: AccountKind,
    day: int,
    description: str,
    cents: int,
    account: str | None = None,
) -> Row:
    posted_on = date(2026, 3, 1) + timedelta(days=day - 1)
    return Row(key, account or kind, kind, posted_on, description, merchant_key(description), cents)


PAID_FROM_CHEQUING = [
    "TD VISA PREAUTH PYMT",
    "INTERNET BILL PAYMENT CIBC VISA",
    "ROYAL BANK MASTERCARD",
    "CAPITAL ONE MASTERCARD",
    "BMO MASTERCARD",
    "SCOTIA VISA",
    "AMEX CARDS",
    "AMERICAN EXPRESS",
    "MBNA CANADA BANK",
    "TANGERINE CREDIT CARD",
    "MB-CREDIT CARD/LOC PAY.",
    "INTERNET BILL PAY 000000112233 CIBC CARD PRODUCTS",
    "CIBC VISA 1234 PAY",
    "CANADIAN TIRE MASTERCARD",
    "WALMART MASTERCARD",
    "COSTCO MASTERCARD",
    "ROGERS BANK MASTERCARD",
    "PAIEMENT VISA DESJARDINS",
    "Paiement de carte de crédit",
    "BILL PAYMENT PC FINANCIAL MASTERCARD",
    "VISA PAYMENT",
    "PAYMENT TO MASTERCARD",
    "INTERNET BILL PAY VISA",
]


@pytest.mark.parametrize("description", PAID_FROM_CHEQUING)
def test_paying_a_card_is_a_transfer_even_if_the_card_was_never_added(description: str) -> None:
    assert is_card_payment(description, -50_000, on_card=False)
    assert categorize(description, -50_000, {}) == (Category.TRANSFERS, CategorySource.RULE)


@pytest.mark.parametrize(
    ("description", "category"),
    [
        ("VISA DEBIT PURCHASE KESTREL", Category.UNCATEGORIZED),
        ("VISA DEBIT NETFLIX.COM", Category.SUBSCRIPTIONS),
        ("DEBIT MASTERCARD KESTREL", Category.UNCATEGORIZED),
        ("TD PREPAID VISA", Category.UNCATEGORIZED),
        ("VISA", Category.UNCATEGORIZED),
        ("VISA APPLE PAY STARBUCKS", Category.DINING),
        ("CREDIT CARD INSURANCE", Category.INSURANCE),
        ("CANADIAN TIRE #123", Category.SHOPPING),
        ("WAL-MART #1001 VISA GIFT CARD", Category.UNCATEGORIZED),
        ("METRO PAY PARKING VISA", Category.TRANSPORT),
        ("ROGERS WIRELESS", Category.UTILITIES),
        ("COSTCO WHOLESALE W1", Category.GROCERIES),
        ("BILL PAYMENT TORONTO HYDRO", Category.UTILITIES),
    ],
)
def test_purchases_and_bills_are_not_card_payments(description: str, category: Category) -> None:
    assert not is_card_payment(description, -5_000, on_card=False)
    assert categorize(description, -5_000, {})[0] is category


@pytest.mark.parametrize(
    "description",
    [
        "PAIEMENT - MERCI",
        "PAYMENT FROM - ***",
        "SCOTIABANK MOBILE PAYMENT",
        "CUSTOMER PAYMENT",
        "PAYMENT - THANK YOU",
        "PRE-AUTHORIZED PYMT",
        "Paiement reçu",
    ],
)
def test_a_payment_onto_a_card_is_a_transfer(description: str) -> None:
    assert categorize(description, 50_000, {}, kind=CARD)[0] is Category.TRANSFERS


@pytest.mark.parametrize(
    "description", ["PAYPAL PAYMENT KESTREL", "KESTREL REFUND PAYMENT", "KESTREL & CO"]
)
def test_a_refund_onto_a_card_is_not_a_payment(description: str) -> None:
    assert not is_card_payment(description, 5_000, on_card=True)


def test_a_payment_that_the_card_sent_back_is_a_transfer_too() -> None:
    assert is_card_payment("PAYMENT REVERSAL", -50_000, on_card=True)
    assert not is_card_payment("PAYMENT PROCESSING CO", -5_000, on_card=True)


@pytest.mark.parametrize(
    "description",
    [
        "BR TO BR 0417",
        "WWW TRF DDA",
        "TFR-TO SAVINGS",
        "Virement entre comptes",
        "TFSA DEPOSIT",
        "SCOTIALINE LOC PAYMENT",
    ],
)
def test_transfer_wording(description: str) -> None:
    assert is_move_wording(description, -5_000)
    assert categorize(description, -5_000, {})[0] is Category.TRANSFERS


@pytest.mark.parametrize(
    "description",
    [
        "INTERAC E-TRANSFER SAM",
        "VIREMENT INTERAC SAM",
        "LAND TRANSFER TAX",
        "PAYROLL TRANSFER",
        "SHAWARMA HOUSE",
    ],
)
def test_not_transfer_wording(description: str) -> None:
    assert not is_move_wording(description, -5_000)


@pytest.mark.parametrize(
    "description",
    [
        "CREDIT CARD PAYMENT INTEREST CHARGE",
        "BALANCE TRANSFER FEE",
        "TRANSFER FEE",
        "RETAIL INTEREST",
        "CASH INTEREST",
        "INTERAC E-TRANSFER FEE",
        "ANNUAL FEE",
        "TD VISA ANNUAL FEE",
        "LATE PAYMENT",
        "LATE PAYMENT FEE",
        "Frais mensuels",
        "Intérêts sur achats",
    ],
)
def test_real_fees_stay_fees(description: str) -> None:
    for kind in (CARD, CHEQUING):
        assert categorize(description, -1_500, {}, kind=kind) == (
            Category.FEES,
            CategorySource.RULE,
        )


@pytest.mark.parametrize(
    "description",
    [
        "TIM HORTONS COFFEE",
        "COFFEE",
        "CONDO FEE",
        "PINTEREST",
        "ID CARD FEE",
        "MARCHE FRAIS",
        "MORTGAGE INTEREST",
    ],
)
def test_these_only_look_like_fees(description: str) -> None:
    assert not is_fee(description, -1_500)


def test_interest_that_was_earned_is_money_in() -> None:
    assert categorize("INTEREST PAID", 1_500, {})[0] is Category.INCOME


def test_the_ai_can_never_answer_fees_or_transfers() -> None:
    assert check_choices({0: "fees", 1: "transfers", 2: "dining"}, 3) == {2: Category.DINING}


# Pairs


def test_one_worded_half_is_enough() -> None:
    rows = [
        row("a", CHEQUING, 1, "WWW PMT 8837", -50_000),
        row("b", CARD, 3, "PAYMENT THANK YOU", 50_000),
        row("c", CHEQUING, 9, "TFR-TO 6112", -20_000),
        row("d", SAVINGS, 9, "DEPOSIT 001", 20_000),
    ]
    assert find_moves(rows) == {"a", "b", "c", "d"}
    decided = decide(rows, set(), {}, {}, [])
    assert set(decided.values()) == {(Category.TRANSFERS, CategorySource.MOVE)}


def test_no_wording_on_either_side_means_no_pair() -> None:
    rows = [
        row("a", CHEQUING, 1, "KESTREL & CO", -5_000),
        row("b", CARD, 1, "LUMEN STUDIO", 5_000),
        row("c", SAVINGS, 1, "DEPOSIT 001", 5_000),
    ]
    assert find_moves(rows) == set()


@pytest.mark.parametrize(
    "other",
    [
        "WINNERS #221",
        "WINNERS REFUND",
        "KESTREL REFUND",
        "NORTHSHORE PAYROLL",
        "CANADA CHILD BENEFIT",
        "INTEREST PAID",
        "CASH DEPOSIT",
    ],
)
def test_a_half_that_says_otherwise_blocks_the_pair(other: str) -> None:
    rows = [
        row("a", CHEQUING, 1, "TFR-TO 6112", -5_000),
        row("b", SAVINGS, 1, other, 5_000),
    ]
    assert find_moves(rows) == set()


def test_a_refund_and_an_unrelated_purchase_are_not_a_pair() -> None:
    rows = [
        row("refund", CARD, 2, "WINNERS #221", 5_000),
        row("purchase", CHEQUING, 2, "KESTREL & CO", -5_000),
        row("other card", CARD, 2, "KESTREL & CO", -5_000, "second card"),
    ]
    assert find_moves(rows) == set()


def test_a_purchase_on_another_card_never_pays_a_card() -> None:
    rows = [
        row("paid", CARD, 2, "PAYMENT THANK YOU", 5_000),
        row("purchase", CARD, 2, "KESTREL & CO", -5_000, "second card"),
    ]
    assert find_moves(rows) == set()


@pytest.mark.parametrize(("days", "paired"), [(-6, False), (-5, True), (5, True), (6, False)])
def test_halves_are_at_most_five_days_apart(days: int, paired: bool) -> None:
    rows = [
        row("a", CHEQUING, 10, "WWW PMT 8837", -50_000),
        row("b", CARD, 10 + days, "PAYMENT THANK YOU", 50_000),
    ]
    assert bool(find_moves(rows)) is paired


def test_the_same_account_or_a_different_amount_never_pairs() -> None:
    rows = [
        row("a", CHEQUING, 1, "TFR-TO 6112", -5_000),
        row("b", CHEQUING, 1, "TFR-FR 6112", 5_000),
        row("c", SAVINGS, 1, "DEPOSIT", 5_001),
    ]
    assert find_moves(rows) == set()


def test_two_equal_payments_pair_one_to_one() -> None:
    rows = [
        row("a1", CHEQUING, 2, "WWW PMT 8837", -50_000),
        row("a2", CHEQUING, 16, "WWW PMT 8837", -50_000),
        row("b1", CARD, 3, "PAYMENT THANK YOU", 50_000),
        row("b2", CARD, 18, "PAYMENT THANK YOU", 50_000),
        row("extra", CHEQUING, 17, "KESTREL & CO", -50_000),
    ]
    pairs = pair_moves(rows)
    assert (pairs["a1"], pairs["b1"]) == ("b1", "a1")
    assert len(pairs) == 4


def test_better_wording_wins_over_a_nearer_day() -> None:
    rows = [
        row("shop", CHEQUING, 3, "KESTREL & CO", -50_000),
        row("payment", CHEQUING, 1, "TD VISA PREAUTH PYMT", -50_000),
        row("card", CARD, 3, "PAYMENT THANK YOU", 50_000),
    ]
    assert find_moves(rows) == {"payment", "card"}


def test_card_payment_wording_only_pairs_with_something_owed() -> None:
    rows = [
        row("a", CHEQUING, 1, "TD VISA PREAUTH PYMT", -50_000),
        row("b", SAVINGS, 1, "DEPOSIT", 50_000),
    ]
    assert find_moves(rows) == set()
    assert find_moves([rows[0], row("c", LOAN, 1, "PAYMENT 001", 50_000)]) == {"a", "c"}


def test_e_transfers_pair_only_when_there_is_no_doubt() -> None:
    out = row("a", CHEQUING, 1, "INTERAC E-TRANSFER 8812", -20_000)
    into = row("b", SAVINGS, 2, "INTERAC E-TRANSFER 8812", 20_000)
    second = row("c", SAVINGS, 1, "INTERAC E-TRANSFER SAM", 20_000)
    late = row("d", SAVINGS, 3, "INTERAC E-TRANSFER 8812", 20_000)
    card = row("e", CARD, 1, "PAYMENT THANK YOU", 20_000)
    assert find_moves([out, into]) == {"a", "b"}
    assert find_moves([out, into, second]) == set()
    assert find_moves([out, late]) == set()
    assert find_moves([out, card]) == set()


def test_a_hand_row_can_be_the_other_half_but_is_never_decided() -> None:
    rows = [
        row("a", CHEQUING, 1, "WWW PMT 8837", -50_000),
        row("b", CARD, 1, "PAYMENT THANK YOU", 50_000),
    ]
    assert decide(rows, {"b"}, {}, {}, []) == {"a": (Category.TRANSFERS, CategorySource.MOVE)}


def test_fees_given_to_one_card_do_not_leak_to_a_longer_name() -> None:
    rows = [row("a", CHEQUING, 1, "CIBC VISA 1234 PAY", -50_000)]
    assert decide(rows, set(), {"CIBC VISA": "fees"}, {}, [])["a"][0] == Category.TRANSFERS


def test_interest_on_the_same_card_and_day_stays_a_fee() -> None:
    rows = [
        row("a", CHEQUING, 1, "TD VISA PREAUTH PYMT", -2_100),
        row("b", CARD, 1, "PAYMENT THANK YOU", 2_100),
        row("c", CARD, 1, "RETAIL INTEREST", -2_100),
    ]
    decided = decide(rows, set(), {}, {}, [])
    assert decided["c"] == (Category.FEES, CategorySource.RULE)
    assert decided["a"][0] == decided["b"][0] == Category.TRANSFERS


def test_the_same_words_are_decided_apart_for_each_direction_and_kind_of_account() -> None:
    rows = [
        row("sent", CHEQUING, 1, "INTERAC E-TRANSFER SAM", -5_000),
        row("nothing", CHEQUING, 1, "INTERAC E-TRANSFER SAM", 0),
        row("received", CHEQUING, 9, "INTERAC E-TRANSFER SAM", 7_000),
        row("chequing", CHEQUING, 1, "MYSTERY LTD", 300),
        row("card", CARD, 1, "MYSTERY LTD", 300),
        row("loan", LOAN, 1, "MYSTERY LTD", 300),
    ]
    forward = decide(rows, set(), {}, {}, [])
    assert forward == decide(rows[::-1], set(), {}, {}, [])
    found = {key: category for key, (category, _) in forward.items()}
    assert (found["sent"], found["received"]) == ("uncategorized", "income")
    assert (found["chequing"], found["card"], found["loan"]) == (
        "income",
        "uncategorized",
        "uncategorized",
    )


# When in doubt, money stays visible. Each of these once hid real spending or real income.


def sorts_as(rows: list[Row], key: str) -> str:
    return decide(rows, set(), {}, {}, [])[key][0]


@pytest.mark.parametrize(
    "purchase",
    [
        "CONTACTLESS INTERAC PURCHASE - 2476 KESTREL & CO",
        "POS PURCHASE 8831 KESTREL",
        "POS 8831",
        "ACHAT 8831",
        "VISA DEBIT RETAIL PURCHASE KESTREL",
        "VISA DEBIT 8831",
        "DEBIT MASTERCARD 8831",
        "HONDA FINANCE",
    ],
)
def test_a_purchase_never_pays_a_card(purchase: str) -> None:
    rows = [
        row("bought", CHEQUING, 2, purchase, -50_000),
        row("card", CARD, 2, "PAYMENT - THANK YOU", 50_000),
    ]
    assert find_moves(rows) == set()
    assert sorts_as(rows, "bought") != Category.TRANSFERS
    real = row("real", CHEQUING, 5, "WWW PMT 8837", -50_000)
    assert find_moves([*rows, real]) == {"real", "card"}


def test_a_payee_with_other_unmatched_debits_is_a_bill() -> None:
    bill = [
        row("this month", CHEQUING, 9, "WWW PMT 8837", -50_000),
        row("last month", CHEQUING, 1, "WWW PMT 8837", -48_000),
    ]
    card = row("card", CARD, 9, "PAYMENT - THANK YOU", 50_000)
    assert find_moves([*bill, card]) == set()
    # The card is free again for the half that really paid it.
    real = row("real", CHEQUING, 11, "EFT DEBIT 01", -50_000)
    assert find_moves([*bill, card, real]) == {"real", "card"}


@pytest.mark.parametrize(
    "received", ["NORTHSHORE DESIGN", "DEPOSIT NORTHSHORE DESIGN", "PAYMENT 8831", "PAY 8831"]
)
def test_money_from_a_company_is_never_a_move(received: str) -> None:
    rows = [
        row("out", CHEQUING, 2, "WEALTHSIMPLE INVEST", -50_000),
        row("pay", SAVINGS, 2, received, 50_000),
    ]
    assert find_moves(rows) == set()
    is_pay = received == "PAY 8831"
    assert sorts_as(rows, "pay") == (Category.PAY if is_pay else Category.INCOME)
    for wording in ("DEPOSIT", "CREDIT MEMO", "EFT CREDIT", "TANGERINE", "EQ BANK 01", "004417"):
        real = row("real", SAVINGS, 5, wording, 50_000)
        assert find_moves([*rows, real]) == {"out", "real"}


@pytest.mark.parametrize("kind", [CARD, LOAN])
def test_a_refund_never_pairs_with_a_transfer(kind: AccountKind) -> None:
    rows = [
        row("out", CHEQUING, 2, "TRANSFER TO SAVINGS", -5_000),
        row("refund", kind, 2, "KESTREL & CO", 5_000),
        row("credit", kind, 2, "CREDIT 001", 5_000),
    ]
    assert find_moves(rows) == set()
    assert sorts_as(rows, "refund") == Category.UNCATEGORIZED
    assert find_moves([*rows, row("real", SAVINGS, 4, "DEPOSIT", 5_000)]) == {"out", "real"}


@pytest.mark.parametrize(
    "description",
    [
        "VIREMENT ENTRE PERSONNES",
        "VIREMENT - ACCESD INTERNET /A JEAN TREMBLAY",
        "VIREMENT - ACCESD INTERNET /DE JEAN TREMBLAY",
        "INTERAC VIREMENT",
        "INTERAC E-TRF SAM",
        "INTERAC TRANSFER",
        "INTERAC ETRNSFR SENT SAM",
    ],
)
def test_money_to_and_from_people_is_never_a_transfer(description: str) -> None:
    assert is_person_to_person(description)
    assert categorize(description, -5_000, {}) == (Category.UNCATEGORIZED, CategorySource.NONE)
    assert categorize(description, 5_000, {})[0] is Category.INCOME
    rows = [
        row("out", CHEQUING, 2, description, -5_000),
        row("in", SAVINGS, 2, "TFR-FR 6112", 5_000),
    ]
    assert find_moves(rows) == set()


def test_a_name_left_in_a_shop_name_stays_private() -> None:
    assert merchant_key("INTERAC TRANSFER SAM") == "TRANSFER SAM"
    assert may_name_a_person("TRANSFER SAM")
    assert may_name_a_person("VIREMENT SAM")
    assert not may_name_a_person("KESTREL & CO")
    answered = {"TRANSFER": (Category.HOUSING, CategorySource.USER)}
    assert categorize("INTERAC TRANSFER SAM", -5_000, answered)[0] is Category.UNCATEGORIZED


def test_a_bare_virement_needs_its_other_half() -> None:
    out = row("out", CHEQUING, 2, "VIREMENT 8837", -5_000)
    into = row("in", SAVINGS, 3, "VIREMENT 8837", 5_000)
    assert sorts_as([out], "out") == Category.UNCATEGORIZED
    assert sorts_as([into], "in") == Category.INCOME
    assert find_moves([out, into]) == {"out", "in"}


@pytest.mark.parametrize(
    "description",
    [
        "VIREMENT VERS EPARGNE",
        "VIREMENT ENTRE COMPTES",
        "VIREMENT AU CELI",
        "COTISATION REER",
        "CELI DEPOT",
    ],
)
def test_own_account_wording_in_french_decides_alone(description: str) -> None:
    assert categorize(description, -5_000, {})[0] is Category.TRANSFERS


@pytest.mark.parametrize(
    "paid",
    [
        "TD CASH BACK VISA INFINITE",
        "SIMPLII CASH BACK VISA",
        "CIBC COSTCO MC",
        "ROGERS WORLD ELITE MASTERCARD",
        "MC PAYMENT",
        "BILL PAYMENT M/C",
    ],
)
def test_long_card_names_are_card_payments(paid: str) -> None:
    rows = [
        row("out", CHEQUING, 2, paid, -50_000),
        row("in", CARD, 3, "PAYMENT THANK YOU", 50_000),
    ]
    assert sorts_as(rows[:1], "out") == Category.TRANSFERS
    assert find_moves(rows) == {"out", "in"}


def test_the_wording_bmo_uses_for_both_halves() -> None:
    rows = [
        row("out", CHEQUING, 2, "[CW]TF 0004#1234-567", -50_000),
        row("in", CARD, 2, "TRSF FROM/DE ACCT/CPTE 1234-XXXX-567", 50_000),
    ]
    assert find_moves(rows) == {"out", "in"}
    for one in rows:
        assert sorts_as([one], one.id) == Category.TRANSFERS


@pytest.mark.parametrize("name", ["MC DONALDS PAYMENT", "PAYMENT MC DONALDS", "DEBIT MC KESTREL"])
def test_mc_can_also_start_a_name(name: str) -> None:
    assert not is_card_payment(name, -5_000, on_card=False)


@pytest.mark.parametrize(
    "bought", ["GREYHOUND TRF", "BOUTIQUE CELI", "CELI CAFE", "AIRPORT TRANSFER CANCUN"]
)
def test_card_purchases_that_sound_like_transfers(bought: str) -> None:
    rows = [
        row("bought", CARD, 2, bought, -5_000),
        row("in", CHEQUING, 2, "TFR-FR 6112", 5_000),
    ]
    assert sorts_as(rows, "bought") != Category.TRANSFERS
    assert find_moves(rows) == set()
    real = row("real", CARD, 4, "CASH ADVANCE TRANSFER", -5_000)
    assert find_moves([*rows, real]) == {"real", "in"}


@pytest.mark.parametrize("description", ["BALANCE TRANSFER", "CASH ADVANCE TFR 8837"])
def test_borrowed_money_moving_off_a_card_is_a_transfer(description: str) -> None:
    assert categorize(description, -5_000, {}, kind=CARD)[0] is Category.TRANSFERS


def test_money_drawn_from_a_line_of_credit_still_moves() -> None:
    assert categorize("TFR-TO 6112", -5_000, {}, kind=LOAN)[0] is Category.TRANSFERS


@pytest.mark.parametrize("refund", ["THANK YOU CARDS CO", "SPA PAYMENT", "MERCI"])
def test_a_card_refund_that_sounds_like_a_payment(refund: str) -> None:
    rows = [
        row("refund", CARD, 2, refund, 5_000),
        row("out", CHEQUING, 2, "TD VISA PREAUTH PYMT", -5_000),
    ]
    assert sorts_as(rows, "refund") != Category.TRANSFERS
    assert find_moves(rows) == set()
    real = row("real", CARD, 4, "PAYMENT - THANK YOU", 5_000)
    assert find_moves([*rows, real]) == {"real", "out"}


def test_a_shops_own_card_and_a_mortgage_can_still_be_paid() -> None:
    assert categorize("WALMART MASTERCARD PAYMENT", 5_000, {}, kind=CARD)[0] is Category.TRANSFERS
    assert categorize("MORTGAGE PAYMENT", 5_000, {}, kind=LOAN)[0] is Category.TRANSFERS
