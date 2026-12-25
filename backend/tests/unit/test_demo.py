from datetime import date

import pytest

from affordly.domain.categories import Category
from affordly.domain.categorize import categorize, merchant_key
from affordly.domain.demo import PAY_CENTS, build_demo
from affordly.domain.ledger import Entry
from affordly.domain.periods import PayFrequency, monthly_pay
from affordly.domain.recurring import find_recurring
from affordly.domain.spending import typical_month


@pytest.mark.parametrize("today", [date(2026, 3, 1), date(2026, 12, 25), date(2028, 2, 29)])
def test_demo_tells_the_same_story_on_any_day(today: date) -> None:
    demo = build_demo(today)
    entries = [
        Entry(name, r.posted_on, merchant_key(r.description), r.amount_cents,
              categorize(r.description, r.amount_cents, {})[0])
        for name, rows in (("chequing", demo.chequing), ("card", demo.card))
        for r in rows
    ]  # fmt: skip
    assert all(entry.posted_on <= today for entry in entries)
    assert demo.next_pay_date > today
    recurring = {charge.merchant: charge for charge in find_recurring(entries, today)}
    assert recurring["NETFLIX.COM"].increase_cents == 200
    assert recurring["MAPLEVIEW PROPERTY MGMT RENT"].is_active
    assert any(entry.category is Category.UNCATEGORIZED for entry in entries)
    pay = monthly_pay(PAY_CENTS, PayFrequency.BIWEEKLY)
    assert pay * 60 < typical_month(entries).total_cents * 100 < pay * 90
