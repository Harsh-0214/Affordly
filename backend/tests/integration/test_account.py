import csv
import io
import json
from datetime import date

from httpx import AsyncClient
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from affordly.db import get_engine
from affordly.domain.challenges import ChallengeKind
from affordly.models import Base, ChallengeRow, TextRuleRow, Transaction
from affordly.services.account import EXPORTED
from tests.integration.conftest import PASSWORD, NewClient, SignUp
from tests.integration.test_house import PLAN
from tests.integration.test_imports import request

STATEMENT = """Date,Description,Amount
2026-03-01,"=HYPERLINK(""http://evil"")",-20.00
2026-03-02,TIM HORTONS,-4.50
"""


async def fill(client: AsyncClient) -> None:
    await client.post("/api/imports", json=request(STATEMENT))
    item = (await client.get("/api/transactions")).json()["items"][0]
    await client.patch(f"/api/transactions/{item['id']}/category", json={"category": "giving"})
    await client.patch("/api/profile", json={"cash_cents": 5_000})
    await client.put("/api/budget/targets/dining", json={"target_cents": 100})
    goal = {"name": "Trip", "target_cents": 100, "saved_cents": 0, "monthly_cents": 0}
    await client.post("/api/goals", json=goal)
    await client.put("/api/house", json=PLAN)
    bill = {"name": "Dues", "amount_cents": 1, "frequency": "once", "first_date": "2026-03-01"}
    await client.post("/api/payments", json=bill)
    await client.post("/api/categories", json={"name": "Coffee", "is_need": False})
    cash = {"symbol": "CASH", "quantity": "1.5", "value_cents": 1}
    tfsa = {"account_name": "TFSA", "account_kind": "tfsa", "holdings": [cash]}
    await client.put("/api/investments", json=tfsa)
    opinion = {"merchant": "TIM HORTONS", "opinion": "keep"}
    await client.put("/api/worth-it/opinions", json=opinion)
    parts = [{"amount_cents": 250, "category": "dining"}, {"amount_cents": 200, "owed_by": "Sam"}]
    coffee = (await client.get("/api/transactions?search=tim")).json()["items"][0]
    await client.put(f"/api/transactions/{coffee['id']}/split", json={"parts": parts})
    await client.post("/api/wishes", json={"name": "Tent", "price_cents": 20_000})
    await client.put(f"/api/refunds/{coffee['id']}", json={"amount_cents": 100})
    async with async_sessionmaker(get_engine())() as session:
        owner = await session.scalar(select(Transaction.user_id).limit(1))
        session.add(TextRuleRow(user_id=owner, text="paydirect", category="entertainment"))
        session.add(
            ChallengeRow(
                user_id=owner,
                kind=ChallengeKind.QUIET,
                starts_on=date(2026, 3, 1),
                ends_on=date(2026, 3, 7),
                target_cents=0,
                target_days=3,
                usual_cents=100,
            )
        )
        await session.commit()


async def test_export_holds_everything_and_only_your_own(
    alice: AsyncClient, bob: AsyncClient
) -> None:
    await fill(alice)
    exported = await alice.get("/api/me/export")
    assert "attachment" in exported.headers["content-disposition"]
    data = exported.json()
    assert data["account"]["email"] == "alice@example.com"
    for name in EXPORTED:
        assert data[name], f"{name} is missing"
    assert "password" not in json.dumps(data)

    theirs = (await bob.get("/api/me/export")).json()
    assert all(theirs[name] == [] for name in EXPORTED)
    assert (await bob.get("/api/me/export/transactions")).text.count("\n") == 1


def test_every_table_with_personal_data_is_exported() -> None:
    owned = {t.name for t in Base.metadata.sorted_tables if "user_id" in t.columns}
    assert owned - {"access_token"} == {model.__tablename__ for model in EXPORTED.values()}


async def test_exported_transactions_cannot_run_formulas(alice: AsyncClient) -> None:
    await fill(alice)
    response = await alice.get("/api/me/export/transactions")
    rows = list(csv.reader(io.StringIO(response.text)))
    assert rows[0] == ["Date", "Account", "Description", "Amount", "Category"]
    assert rows[1][2].startswith("'=")
    assert rows[1][3] == "-20.00"
    assert [row[2:] for row in rows[2:]] == [
        ["TIM HORTONS", "-2.50", "dining"],
        ["TIM HORTONS (owed by Sam)", "-2.00", "transfers"],
    ]


async def test_deleting_an_account_removes_every_row(alice: AsyncClient, db: AsyncSession) -> None:
    await fill(alice)
    wrong = await alice.post("/api/me/delete", json={"password": "not it"})
    assert wrong.status_code == 422
    assert "password" in wrong.json()["error"]["fields"]
    assert (await alice.post("/api/me/delete", json={})).status_code == 422
    assert (await alice.post("/api/me/delete", json={"password": PASSWORD})).status_code == 204
    assert (await alice.get("/api/me")).status_code == 401
    for table in Base.metadata.sorted_tables:
        assert await db.scalar(select(func.count()).select_from(table)) == 0, table.name


async def test_deleting_one_account_leaves_others_alone(
    alice: AsyncClient, bob: AsyncClient
) -> None:
    await fill(bob)
    before = (await bob.get("/api/me/export")).json()
    await alice.post("/api/me/delete", json={"password": PASSWORD})
    assert (await bob.get("/api/me/export")).json() == before


async def test_the_demo_can_be_deleted_without_a_password(client: AsyncClient) -> None:
    await client.post("/api/demo", json={})
    refused = await client.post(
        "/api/me/password", json={"current_password": "x", "new_password": "a long password"}
    )
    assert refused.status_code == 409
    assert (await client.post("/api/me/delete", json={})).status_code == 204
    assert (await client.get("/api/me")).status_code == 401


async def test_changing_a_password_signs_out_other_devices(
    sign_up: SignUp, new_client: NewClient
) -> None:
    first = await sign_up("carol@example.com")
    second = new_client()
    login = {"username": "carol@example.com", "password": PASSWORD}
    assert (await second.post("/api/auth/login", data=login)).status_code == 204

    async def change(current: str, new: str) -> tuple[int, dict[str, str]]:
        response = await first.post(
            "/api/me/password", json={"current_password": current, "new_password": new}
        )
        fields = {} if response.status_code == 204 else response.json()["error"]["fields"]
        return response.status_code, fields

    status, fields = await change("wrong", "another good password")
    assert (status, set(fields)) == (422, {"current_password"})
    status, fields = await change(PASSWORD, "short")
    assert (status, set(fields)) == (422, {"new_password"})
    assert await change(PASSWORD, "another good password") == (204, {})

    assert (await first.get("/api/me")).status_code == 200
    assert (await second.get("/api/me")).status_code == 401
    assert (await second.post("/api/auth/login", data=login)).status_code == 400
