from datetime import date

from affordly.domain.accounts import (
    AccountKind,
    Balance,
    spending_money,
    total_owed,
    total_owned,
    total_spendable,
)

NEW, OLD = date(2026, 3, 9), date(2026, 3, 1)
CHEQUING = Balance(AccountKind.CHEQUING, 200_000, NEW, is_spendable=True)
TFSA = Balance(AccountKind.TFSA, 1_500_000, NEW, is_spendable=False)
CARD = Balance(AccountKind.CREDIT_CARD, 65_000, OLD, is_spendable=False)
LOAN = Balance(AccountKind.LOAN, 900_000, OLD, is_spendable=False)


def test_totals_split_what_is_owned_from_what_is_owed() -> None:
    everything = [CHEQUING, TFSA, CARD, LOAN]
    assert total_owned(everything) == 1_700_000
    assert total_owed(everything) == 965_000
    assert total_spendable(everything) == 200_000


def test_spending_money_leaves_out_savings_and_loans_but_covers_cards() -> None:
    money = spending_money([CHEQUING, TFSA, CARD, LOAN])
    assert money is not None
    assert (money.cash_cents, money.card_debt_cents) == (200_000, 65_000)
    assert money.updated_on == OLD


def test_a_savings_account_counts_when_the_person_says_so() -> None:
    savings = Balance(AccountKind.SAVINGS, 50_000, NEW, is_spendable=True)
    money = spending_money([CHEQUING, savings])
    assert money is not None
    assert money.cash_cents == 250_000


def test_a_card_marked_spendable_is_still_debt() -> None:
    card = Balance(AccountKind.CREDIT_CARD, 65_000, NEW, is_spendable=True)
    assert spending_money([card]) is None


def test_no_spending_money_without_an_account_to_spend_from() -> None:
    assert spending_money([]) is None
    assert spending_money([TFSA, CARD]) is None
