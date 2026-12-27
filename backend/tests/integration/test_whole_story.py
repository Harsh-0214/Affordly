"""One person's files, imported in every order, from the bank to the month's totals."""

from itertools import permutations
from typing import Any

import pytest
from httpx import AsyncClient

from tests.integration.test_imports import request

CHEQUING = """Date,Description,Amount
2026-03-02,PAYDIRECT*LUCKY,-40.00
2026-03-03,PAYDIRECT*TICKETS,-25.00
2026-03-06,ACME LTD PAYROLL,1500.00
2026-03-09,TD VISA A1B2C3,-500.00
2026-03-10,TRANSFER TO SAVINGS,-200.00
2026-03-11,MONTHLY ACCOUNT FEE,-4.00
2026-03-20,ACME LTD PAYROLL,1500.00
"""
CARD = """Date,Description,Amount
2026-03-04,LOBLAWS #12,-300.00
2026-03-05,TIM HORTONS #4,-5.00
2026-03-10,PAYMENT - THANK YOU,500.00
2026-03-15,INTEREST CHARGES,-12.00
"""
SAVINGS = """Date,Description,Amount
2026-03-10,TRANSFER FROM CHEQUING,200.00
2026-03-31,INTEREST PAID,1.00
"""
FILES = {
    "Chequing": (CHEQUING, "chequing"),
    "Visa": (CARD, "credit_card"),
    "Savings": (SAVINGS, "savings"),
}


async def import_file(client: AsyncClient, name: str, content: str, kind: str) -> None:
    body = {**request(content), "account_name": name, "account_kind": kind}
    assert (await client.post("/api/imports", json=body)).status_code == 200


async def rows(client: AsyncClient) -> dict[str, dict[str, Any]]:
    items = (await client.get("/api/transactions")).json()["items"]
    return {item["description"]: item for item in items}


@pytest.mark.parametrize("order", list(permutations(FILES)))
async def test_only_real_spending_counts(alice: AsyncClient, order: tuple[str, ...]) -> None:
    for name in order:
        await import_file(alice, name, *FILES[name])
    found = {name: item["category"] for name, item in (await rows(alice)).items()}
    assert found == {
        "PAYDIRECT*LUCKY": "uncategorized",
        "PAYDIRECT*TICKETS": "uncategorized",
        "ACME LTD PAYROLL": "pay",
        "TD VISA A1B2C3": "transfers",
        "TRANSFER TO SAVINGS": "transfers",
        "MONTHLY ACCOUNT FEE": "fees",
        "LOBLAWS #12": "groceries",
        "TIM HORTONS #4": "dining",
        "PAYMENT - THANK YOU": "transfers",
        "INTEREST CHARGES": "fees",
        "TRANSFER FROM CHEQUING": "transfers",
        "INTEREST PAID": "income",
    }
    months = (await alice.get("/api/insights")).json()["history"]
    assert [(month["in_cents"], month["out_cents"]) for month in months] == [
        (3_001_00, 40_00 + 25_00 + 4_00 + 300_00 + 5_00 + 12_00)
    ]


async def test_a_rule_with_one_exception_outlives_new_files(alice: AsyncClient) -> None:
    await import_file(alice, "Chequing", *FILES["Chequing"])
    made = await alice.post("/api/categories", json={"name": "Gambling", "is_need": False})
    gambling = made.json()["key"]
    tickets = (await rows(alice))["PAYDIRECT*TICKETS"]["id"]
    await alice.patch(f"/api/transactions/{tickets}/category", json={"category": "giving"})
    rule = {"text": "paydirect", "category": gambling, "leave_alone": []}
    assert (await alice.post("/api/rules", json=rule)).is_success

    newer = "Date,Description,Amount\n2026-04-02,PAYDIRECT*OTHER,-10.00\n"
    await import_file(alice, "Chequing", newer, "chequing")
    await import_file(alice, "Visa", *FILES["Visa"])
    found = {name: item["category"] for name, item in (await rows(alice)).items()}
    assert found["PAYDIRECT*LUCKY"] == found["PAYDIRECT*OTHER"] == gambling
    assert found["PAYDIRECT*TICKETS"] == "giving"
    assert found["TD VISA A1B2C3"] == "transfers"
