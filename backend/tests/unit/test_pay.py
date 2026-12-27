"""Telling pay from every other kind of money that comes in."""

import random
from datetime import date, timedelta

import pytest

from affordly.domain.accounts import AccountKind
from affordly.domain.categories import Category, CategorySource
from affordly.domain.categorize import merchant_key
from affordly.domain.ledger import Entry
from affordly.domain.pay import (
    KnownPay,
    PaySource,
    employer_name,
    find_pay,
    pay_offer,
    pay_summary,
)
from affordly.domain.periods import PayFrequency
from affordly.domain.sorting import decide
from affordly.domain.sorting_types import Row
from affordly.domain.spending import month_grid

START = date(2026, 1, 9)


def row(
    description: str,
    day: date = START,
    cents: int = 172_000,
    kind: AccountKind = AccountKind.CHEQUING,
) -> Row:
    key = f"{description} {day} {cents} {kind}"
    return Row(key, kind, kind, day, description, merchant_key(description), cents)


def every(days: int, times: int, description: str, cents: int = 90_000) -> list[Row]:
    return [row(description, START + timedelta(days=days * n), cents) for n in range(times)]


def is_pay(*rows: Row) -> bool:
    found = find_pay(rows, set())
    assert found in (set(), {r.id for r in rows}), "some rows are pay and some are not"
    return bool(found)


@pytest.mark.parametrize(
    "description",
    [
        "NORTHSHORE DESIGN PAYROLL",
        "PAYROLL DEPOSIT ACME INC",
        "Payroll dep 8837",
        "ACME SALARY",
        "BOULANGERIE LUC PAIE",
        "PAY/PAY ACME LTD",
        "ACME PAY",
        "VACATION PAY ACME",
        "GOVERNMENT OF CANADA PAYROLL",
        "CRA PAYROLL",
        "ACME INC DIRECT DEPOSIT",
        "DIR DEP LAKESIDE STAFFING",
        "MISC DEP ACME LTD.",
        "ARC'TERYX INC DIRECT DEPOSIT",
        "CASINO RAMA PAYROLL",
        "OLG SALARY",
        "TANGERINE PAYROLL",
        "PAY DIRECT DEPOSIT ACME",
    ],
)
def test_one_deposit_with_clear_wording_is_pay(description: str) -> None:
    assert is_pay(row(description))
    assert is_pay(row(description, kind=AccountKind.SAVINGS))


@pytest.mark.parametrize(
    "description",
    [
        "INTERAC E-TRANSFER ACME PAYROLL",
        "E-TFR SAM PAY",
        "ETRANSFER JO",
        "ITEM RETURNED NSF PAYROLL",
        "PAYROLL REVERSAL",
        "ACME PAY REFUND",
        "INTEREST PAID",
        "INTEREST PAY",
        "DIVIDEND ACME INC DIRECT DEPOSIT",
        "CASH DEPOSIT",
        "CHEQUE DEPOSIT ACME INC",
        "MOBILE DEPOSIT",
        "ATM DEP ACME INC",
        "APPLE PAY",
        "GOOGLE PAY",
        "BILL PAY",
        "GST CREDIT DIRECT DEPOSIT",
        "CANADA CCB DIRECT DEPOSIT",
        "CRA DIRECT DEPOSIT",
        "CANADA EI PAY",
        "CPP DIRECT DEPOSIT",
        "OAS DIRECT DEPOSIT",
        "GIS DIRECT DEPOSIT",
        "WSIB DIRECT DEPOSIT",
        "ONTARIO TRILLIUM DEP",
        "CARBON REBATE DIRECT DEPOSIT",
        "CANADA CARBON DIRECT DEPOSIT",
        "DEPOSIT CANADA AE",
        # Betting sites, and borrowed money.
        "PAYDIRECT",
        "PAY DIRECT",
        "GIGADAT INC DIRECT DEPOSIT",
        "BET365",
        "STAKE",
        "OLG",
        "BCLC PLAYNOW",
        "LOTO QUEBEC",
        "CASINO RAMA",
        "POKER STARS",
        "PAY ADVANCE BREE",
        "MONEY MART PAY DAY LOAN",
        "AFFIRM PAY",
        "PAY PARKING TORONTO",
    ],
)
def test_these_are_never_pay_even_when_they_come_like_clockwork(description: str) -> None:
    assert not is_pay(row(description))
    assert not is_pay(*every(14, 6, description))


@pytest.mark.parametrize(
    "description",
    [
        "TRANSFER FROM SAVINGS",
        "WWW TRF DDA",
        "GOVERNMENT CANADA DIRECT DEPOSIT",
        "PROV OF ONTARIO DEP",
        "RENT UNIT B",
        "SUN LIFE INSURANCE CO DIRECT DEPOSIT",
        "PAYPAL",
        "STUDENT LOAN DEP",
        "DEPOSIT",
        # The person's own money, from a bank we have no statements for.
        "TANGERINE",
        "KOHO",
        "KOHO FINANCIAL INC DIRECT DEPOSIT",
        "EQ BANK",
        "SIMPLII FINANCIAL",
        "NEO FINANCIAL",
        "WISE PAYMENTS CANADA INC",
        "TD CANADA TRUST",
        "ROYAL BANK OF CANADA",
        "SCOTIABANK",
        "CIBC",
        "BMO",
    ],
)
def test_other_regular_money_is_not_pay(description: str) -> None:
    assert not is_pay(*every(14, 6, description))


def test_money_out_cards_and_moves_are_never_pay() -> None:
    assert not is_pay(row("ACME PAYROLL", cents=-5_000))
    assert not is_pay(row("ACME PAYROLL", kind=AccountKind.CREDIT_CARD))
    assert not is_pay(row("ACME PAYROLL", kind=AccountKind.TFSA))
    moved = row("ACME PAYROLL")
    assert find_pay([moved], {moved.id}) == set()


def test_a_vague_deposit_needs_a_pattern_or_an_employer() -> None:
    assert not is_pay(row("DIRECT DEPOSIT"))
    assert not is_pay(row("DIRECT DEPOSIT J SMITH"))
    assert is_pay(*every(14, 3, "DIRECT DEPOSIT"))


@pytest.mark.parametrize("gap", [7, 14])
def test_a_steady_deposit_with_no_words_is_pay(gap: int) -> None:
    assert is_pay(*every(gap, 3, "TIM HORTONS"))
    assert is_pay(*[row("KESTREL", START + timedelta(days=gap * n), 80_000 + n * 7_100)
                    for n in range(5)])  # fmt: skip
    assert not is_pay(*every(gap, 2, "TIM HORTONS"))
    assert not is_pay(*every(gap, 6, "TIM HORTONS", 9_999))


def test_twice_a_month_is_a_pattern_and_monthly_alone_is_not() -> None:
    paydays = [date(2026, m, d) for m in (1, 2, 3) for d in (15, 28)]
    assert is_pay(*[row("KESTREL", day) for day in paydays])
    assert not is_pay(*[row("KESTREL", date(2026, m, 1)) for m in range(1, 7)])
    assert not is_pay(*[row("KESTREL", START + timedelta(days=n)) for n in (0, 3, 21, 24, 60)])


def test_amounts_all_over_the_place_are_not_a_pattern() -> None:
    amounts = (20_000, 90_000, 400_000, 95_000, 15_000)
    rows = [row("KESTREL", START + timedelta(days=14 * n), c) for n, c in enumerate(amounts)]
    assert not is_pay(*rows)


def test_a_small_refund_or_one_bonus_does_not_hide_a_job() -> None:
    pay = every(14, 8, "TIM HORTONS")
    refund = row("TIM HORTONS", START + timedelta(days=3), 450)
    bonus = row("TIM HORTONS", START + timedelta(days=20), 400_000)
    assert find_pay([*pay, refund, bonus], set()) == {r.id for r in pay}


def test_a_shop_they_called_spending_needs_payroll_wording() -> None:
    winnings = every(14, 6, "ZORBLAX GAMES", 30_000)
    wages = row("ZORBLAX GAMES PAYROLL")
    assert find_pay([*winnings, wages], set()) == {r.id for r in [*winnings, wages]}
    shops = {"ZORBLAX GAMES", "ZORBLAX GAMES PAYROLL"}
    assert find_pay([*winnings, wages], set(), shops) == {wages.id}
    decided = decide(winnings, set(), {"ZORBLAX GAMES": "own_0123456789abcdef"}, {}, [])
    assert {category for category, _ in decided.values()} == {"own_0123456789abcdef"}


@pytest.mark.parametrize(
    "name", ["PAYDIRECT*LUCKY", "ZORBLAX GAMES", "ZORBLAX INC DIR DEP", "ZORBLAX PAY"]
)
def test_guessed_pay_never_beats_what_the_person_said(name: str) -> None:
    rows = [row(name, START, -5_000)] + [
        row(name, START + timedelta(days=14 * n), cents)
        for n, cents in enumerate((30_000, 25_000, 28_000), start=1)
    ]
    decided = decide(rows, set(), {merchant_key(name): "own_0123456789abcdef"}, {}, [])
    assert set(decided.values()) == {("own_0123456789abcdef", CategorySource.USER)}


def test_an_employer_named_like_a_bank_is_still_an_employer() -> None:
    assert is_pay(*every(14, 3, "WISE OWL BOOKS"))


def test_the_order_of_rows_does_not_matter() -> None:
    rows = [*every(14, 6, "TIM HORTONS"), *every(7, 5, "KESTREL"), *every(30, 5, "RENT")]
    expected = find_pay(rows, set())
    for seed in range(5):
        mixed = list(rows)
        random.Random(seed).shuffle(mixed)  # noqa: S311
        assert find_pay(mixed, set()) == expected


def test_the_sorter_uses_it_after_what_the_person_said() -> None:
    pay = row("ACME PAYROLL")
    assert decide([pay], set(), {}, {}, []) == {pay.id: (Category.PAY, CategorySource.RULE)}
    said = {pay.merchant: "income"}
    assert decide([pay], set(), said, {}, []) == {pay.id: ("income", CategorySource.USER)}


# Who pays, how much, and how often.


def paid(days: list[date], cents: int = 172_000, merchant: str = "ACME PAYROLL") -> list[Entry]:
    return [Entry("a", day, merchant, cents, Category.PAY) for day in days]


def steps(start: date, gap: int, times: int) -> list[date]:
    return [start + timedelta(days=gap * n) for n in range(times)]


def twice_a_month(*pair: int, start: int = 1, months: int = 3, year: int = 2026) -> list[date]:
    """Paid on the Friday before when the date is on a weekend, as real employers do."""
    result = []
    for month in range(start, start + months):
        last = (date(year + month // 12, month % 12 + 1, 1) - timedelta(days=1)).day
        for number in pair:
            day = date(year, month, min(number, last))
            result.append(day - timedelta(days=max(day.weekday() - 4, 0)))
    return result


WEEKLY, BIWEEKLY = PayFrequency.WEEKLY, PayFrequency.BIWEEKLY
TWICE, MONTHLY = PayFrequency.SEMIMONTHLY, PayFrequency.MONTHLY


@pytest.mark.parametrize(
    ("days", "frequency", "following"),
    [
        (steps(date(2026, 1, 2), 7, 6), WEEKLY, date(2026, 2, 13)),
        (steps(date(2026, 1, 2), 14, 6), BIWEEKLY, date(2026, 3, 27)),
        # Across a month end, and across a short February.
        (steps(date(2026, 1, 16), 14, 4), BIWEEKLY, date(2026, 3, 13)),
        (steps(date(2026, 1, 15), 14, 2), BIWEEKLY, date(2026, 2, 12)),
        (twice_a_month(15, 31), TWICE, date(2026, 4, 15)),
        (twice_a_month(1, 15), TWICE, date(2026, 4, 1)),
        (twice_a_month(1, 16), TWICE, date(2026, 4, 1)),
        (twice_a_month(10, 25), TWICE, date(2026, 4, 10)),
        (twice_a_month(15, 31, months=2), TWICE, date(2026, 3, 15)),
        (twice_a_month(15, 31, start=11, months=2), TWICE, date(2027, 1, 15)),
        ([date(2026, m, 25) for m in (1, 2, 3)], MONTHLY, date(2026, 4, 25)),
        ([date(2026, 1, 30), date(2026, 2, 27), date(2026, 3, 31)], MONTHLY, date(2026, 4, 30)),
    ],
)
def test_how_often_and_when_next(
    days: list[date], frequency: PayFrequency, following: date
) -> None:
    [source] = pay_summary(paid(days), max(days))
    assert (source.frequency, source.next_payday) == (frequency, following)
    assert (source.last_payday, source.varies) == (max(days), False)


def test_a_holiday_does_not_move_the_next_payday() -> None:
    days = steps(date(2026, 1, 2), 14, 6)
    days[-1] -= timedelta(days=1)
    [source] = pay_summary(paid(days), days[-1])
    assert (source.frequency, source.next_payday) == (BIWEEKLY, date(2026, 3, 27))


@pytest.mark.parametrize("after", [(0,), (0, 4), (0, 3, 22, 24, 29)])
def test_no_rhythm_means_we_do_not_guess(after: tuple[int, ...]) -> None:
    days = [START + timedelta(days=n) for n in after]
    [source] = pay_summary(paid(days), max(days))
    assert (source.frequency, source.next_payday) == (None, None)
    assert pay_offer([source], KnownPay(None, None, None)) is None


def test_the_summary_is_the_usual_amount_from_each_current_job() -> None:
    today = date(2026, 4, 1)
    shifts = [80_000, 95_000, 70_000, 88_000]
    entries = [
        *paid(steps(date(2026, 2, 6), 14, 4), 172_000, "NORTHSHORE DESIGN PAYROLL"),
        *[
            Entry("a", day, "KESTREL CAFE PAY", cents, Category.PAY)
            for day, cents in zip(steps(date(2026, 3, 6), 7, 4), shifts, strict=True)
        ],
        *paid([today - timedelta(days=46)], 900_000, "OLD JOB PAYROLL"),
        Entry("a", today, "SAM", 500_000, Category.INCOME),
        Entry("a", today, "NORTHSHORE DESIGN PAYROLL", -100, Category.PAY),
    ]
    largest, second = pay_summary(entries, today)
    assert (largest.name, largest.amount_cents, largest.varies) == (
        "NORTHSHORE DESIGN", 172_000, False,
    )  # fmt: skip
    assert (second.name, second.amount_cents, second.varies) == ("KESTREL CAFE", 80_000, True)


def test_pay_split_between_two_accounts_is_one_payday() -> None:
    days = steps(START, 14, 3)
    split = [Entry(a, day, "ACME PAYROLL", 80_000, Category.PAY) for day in days for a in "ab"]
    [source] = pay_summary(split, days[-1])
    assert (source.amount_cents, source.frequency) == (160_000, BIWEEKLY)


@pytest.mark.parametrize(
    ("merchant", "name"),
    [
        ("NORTHSHORE DESIGN PAYROLL", "NORTHSHORE DESIGN"),
        ("PAYROLL DEP ACME INC", "ACME INC"),
        ("PAY/PAY A&W", "A&W"),
        ("DIRECT DEPOSIT", ""),
    ],
)
def test_the_name_leaves_out_the_banks_words(merchant: str, name: str) -> None:
    assert employer_name(merchant) == name


# When to ask.


def source(
    cents: int = 172_000,
    frequency: PayFrequency | None = BIWEEKLY,
    name: str = "ACME",
    since: int = -42,
) -> PaySource:
    paydays = tuple(steps(START + timedelta(days=since), 14, -since // 14 + 1))
    return PaySource(name, cents, frequency, START, START + timedelta(days=14), False, paydays)


@pytest.mark.parametrize(
    ("known", "asks"),
    [
        (KnownPay(None, None, None), True),
        (KnownPay(172_000, BIWEEKLY, None), False),
        (KnownPay(160_000, BIWEEKLY, None), False),
        (KnownPay(150_000, BIWEEKLY, None), True),
        (KnownPay(200_000, BIWEEKLY, None), True),
        (KnownPay(172_000, TWICE, None), True),
        # No means no, until the pay moves by more than a tenth.
        (KnownPay(None, None, 172_000), False),
        (KnownPay(None, None, 160_000), False),
        (KnownPay(None, None, 150_000), True),
        (KnownPay(100_000, BIWEEKLY, 172_000), False),
    ],
)
def test_when_to_ask_about_pay(known: KnownPay, asks: bool) -> None:
    assert pay_offer([source()], known) == (source() if asks else None)


def test_no_to_one_employer_is_not_no_to_another() -> None:
    known = KnownPay(None, None, 172_000, "ACME")
    assert pay_offer([source()], known) is None
    kestrel = source(name="KESTREL")
    assert pay_offer([kestrel], known) == kestrel
    # The smaller job never comes up just because they said no to the larger one.
    assert pay_offer([source(), source(80_000, name="KESTREL")], known) is None


def test_between_jobs_only_a_job_that_started_since_is_offered() -> None:
    def known(days_ago: int) -> KnownPay:
        return KnownPay(None, None, None, None, START - timedelta(days=days_ago))

    old_job = source()
    assert pay_offer([old_job], known(0)) is None
    # The last cheque from the old job can come after they told us.
    assert pay_offer([old_job], known(10)) is None
    new_job = source(name="KESTREL", since=-14)
    assert pay_offer([old_job, new_job], known(15)) == old_job
    assert pay_offer([new_job], known(15)) == new_job


def test_someone_who_typed_what_two_jobs_come_to_is_left_alone() -> None:
    jobs = [source(172_000), source(80_000)]
    assert pay_offer(jobs, KnownPay(None, None, None)) == jobs[0]
    assert pay_offer(jobs, KnownPay(252_000, BIWEEKLY, None)) is None


def test_money_in_is_the_same_whether_it_is_called_pay_or_not() -> None:
    days = steps(START, 14, 6)
    as_pay = month_grid(paid(days))
    as_income = month_grid([Entry("a", day, "X", 172_000, Category.INCOME) for day in days])
    assert as_pay.in_cents == as_income.in_cents
    assert as_pay.out_cents == as_income.out_cents
