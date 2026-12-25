"""Synthetic statements for the demo. No real person, account or bank is involved."""

import random
from dataclasses import dataclass
from datetime import date, timedelta

from affordly.domain.periods import Month
from affordly.domain.statements import StatementRow

PAY_CENTS = 172_000
MONTHS_OF_HISTORY = 6


@dataclass(frozen=True)
class DemoStatements:
    chequing: list[StatementRow]
    card: list[StatementRow]
    next_pay_date: date


MONTHLY_CHEQUING = (
    (1, "MAPLEVIEW PROPERTY MGMT RENT", 152_000),
    (3, "TORONTO HYDRO", 6_840),
    (12, "SONNET INSURANCE", 3_425),
    (28, "MONTHLY FEE", 1_195),
)
MONTHLY_CARD = (
    (4, "NETFLIX.COM", 1_899),
    (7, "SPOTIFY P2F4 STOCKHOLM", 1_269),
    (9, "FIT4LESS TORONTO ON", 1_695),
    (15, "FREEDOM MOBILE", 3_955),
    (18, "TEKSAVVY SOLUTIONS", 6_215),
    (21, "ICLOUD APPLE.COM/BILL", 399),
)
NETFLIX_NEW_PRICE = 2_099


def build_demo(today: date) -> DemoStatements:
    rng = random.Random(20_260_101)  # noqa: S311
    start = Month.of(today).shift(-MONTHS_OF_HISTORY).first
    chequing: list[StatementRow] = []
    card: list[StatementRow] = []

    def spend(rows: list[StatementRow], day: date, name: str, cents: int) -> None:
        if start <= day <= today:
            rows.append(StatementRow(day, name, -cents))

    last_payday = today - timedelta(days=4)
    payday = last_payday
    while payday >= start:
        chequing.append(StatementRow(payday, "NORTHSHORE DESIGN PAYROLL", PAY_CENTS))
        payday -= timedelta(days=14)

    for offset in range(MONTHS_OF_HISTORY + 1):
        month = Month.of(today).shift(offset - MONTHS_OF_HISTORY)
        for day_of_month, name, cents in MONTHLY_CHEQUING:
            wobble = rng.randint(-900, 1_100) if "HYDRO" in name else 0
            spend(chequing, month.first + timedelta(days=day_of_month - 1), name, cents + wobble)
        for day_of_month, name, cents in MONTHLY_CARD:
            recent = offset >= MONTHS_OF_HISTORY - 2
            price = NETFLIX_NEW_PRICE if name == "NETFLIX.COM" and recent else cents
            spend(card, month.first + timedelta(days=day_of_month - 1), name, price)
        if month.first + timedelta(days=23) <= today:
            payment = month.first + timedelta(days=23)
            chequing.append(StatementRow(payment, "VISA PAYMENT", -105_000))
            card.append(StatementRow(payment, "PAYMENT - THANK YOU", 105_000))

    day = start
    while day <= today:
        dining_more = (today - day).days < 25
        if day.weekday() == 5:
            spend(card, day, "NO FRILLS #3921 TORONTO ON", rng.randint(6_200, 9_800))
        if day.weekday() == 2 and rng.random() < 0.6:
            spend(card, day, "FARM BOY #48 TORONTO ON", rng.randint(1_800, 4_200))
        if day.weekday() < 5 and rng.random() < 0.45:
            spend(card, day, "TIM HORTONS #0217 TORONTO ON", rng.randint(289, 1_145))
        if rng.random() < (0.45 if dining_more else 0.15):
            place = rng.choice(["UBER EATS", "KINTON RAMEN TORONTO ON", "PIZZA NOVA #112"])
            spend(card, day, place, rng.randint(1_750, 4_600))
        if day.weekday() in {0, 3} and rng.random() < 0.75:
            spend(card, day, "PRESTO FARE", rng.randint(1_000, 2_000))
        if rng.random() < 0.07:
            place = rng.choice(["AMAZON.CA", "DOLLARAMA #0884", "WINNERS #221", "INDIGO 0282"])
            spend(card, day, place, rng.randint(1_100, 7_900))
        if rng.random() < 0.03:
            spend(card, day, "SHOPPERS DRUG MART #0966", rng.randint(900, 3_800))
        if rng.random() < 0.03:
            spend(card, day, "CINEPLEX #7402", rng.randint(1_499, 3_600))
        day += timedelta(days=1)

    for days_ago, name, cents in (
        (9, "KESTREL & CO 0092", 4_650),
        (23, "LUMEN STUDIO TORONTO ON", 6_200),
        (37, "KESTREL & CO 0092", 2_975),
    ):
        spend(card, today - timedelta(days=days_ago), name, cents)
    card.append(StatementRow(today - timedelta(days=16), "WINNERS #221", 3_499))

    return DemoStatements(
        sorted(chequing, key=lambda row: row.posted_on),
        sorted(card, key=lambda row: row.posted_on),
        last_payday + timedelta(days=14),
    )
