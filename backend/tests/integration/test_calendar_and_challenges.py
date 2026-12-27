from datetime import UTC, date, datetime, timedelta

from httpx import AsyncClient
from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession

from affordly.domain.periods import today_in
from affordly.models import ChallengeRow
from tests.integration.test_categories import make
from tests.integration.test_imports import request

TODAY = today_in("America/Toronto", datetime.now(UTC))


async def spend(client: AsyncClient, rows: list[tuple[date, str, str]]) -> None:
    lines = "\n".join(f"{day},{name},{amount}" for day, name, amount in rows)
    saved = await client.post("/api/imports", json=request(f"Date,Description,Amount\n{lines}\n"))
    assert saved.status_code == 200, saved.text


def lunches(days: int = 70) -> list[tuple[date, str, str]]:
    return [(TODAY - timedelta(days=ago), "TIM HORTONS", "-9.00") for ago in range(0, days, 2)]


async def test_a_year(alice: AsyncClient, bob: AsyncClient) -> None:
    rows = [
        (date(2025, month, day), "TIM HORTONS", "-5.00")
        for month in range(1, 13)
        for day in (1, 31 if month in (1, 3, 5, 7, 8, 10, 12) else 28)
    ]
    await spend(alice, rows)
    recap = (await alice.get("/api/insights/year")).json()["recap"]
    assert (recap["year"], recap["is_whole"], len(recap["months"])) == (2025, True, 12)
    assert recap["out_cents"] == 24 * 500
    # Every month of it can be opened, however long ago it was.
    january = (await alice.get("/api/insights/recap?month=2025-01")).json()["recap"]
    assert january["out_cents"] == 2 * 500
    assert (await alice.get("/api/insights/year?year=2024")).json() == {"recap": None}
    assert (await alice.get("/api/insights/year?year=1")).status_code == 422
    assert (await bob.get("/api/insights/year")).json() == {"recap": None}


async def test_a_calendar(alice: AsyncClient, bob: AsyncClient) -> None:
    pay = {
        "pay_cents": 200_000,
        "pay_frequency": "weekly",
        "next_pay_date": str(TODAY + timedelta(days=1)),
    }
    assert (await alice.patch("/api/profile", json=pay)).status_code < 300
    soon = TODAY + timedelta(days=2)
    bill = {
        "name": "Dues",
        "amount_cents": 5_000,
        "frequency": "once",
        "first_date": str(soon),
    }
    await alice.post("/api/payments", json=bill)
    found = (await alice.get("/api/upcoming/calendar", params={"month": f"{soon:%Y-%m}"})).json()
    assert found["knows_pay"]
    assert [e["name"] for e in found["events"] if e["kind"] == "bill"] == ["Dues"]
    assert {e["amount_cents"] for e in found["events"] if e["kind"] == "pay"} <= {200_000}
    assert (await alice.get("/api/upcoming/calendar?month=2999-01")).status_code == 422
    assert (await alice.get("/api/upcoming/calendar?month=soon")).status_code == 422
    theirs = (await bob.get("/api/upcoming/calendar")).json()
    assert (theirs["events"], theirs["stretches"], theirs["knows_pay"]) == ([], [], False)


async def test_paydays_are_spotted_unless_between_jobs(alice: AsyncClient) -> None:
    pays = [(TODAY - timedelta(days=3 + 14 * ago), "ACME PAYROLL", "2000.00") for ago in range(6)]
    await spend(alice, pays)
    found = (await alice.get("/api/upcoming/calendar")).json()
    assert found["knows_pay"]
    assert found["stretches"][0]["pay_cents"] == 200_000
    await alice.patch("/api/profile", json={"work_status": "between_jobs"})
    assert not (await alice.get("/api/upcoming/calendar")).json()["knows_pay"]


async def test_take_on_a_challenge_and_put_the_money_in_a_goal(
    alice: AsyncClient, bob: AsyncClient, db: AsyncSession
) -> None:
    await spend(alice, lunches())
    offers = (await alice.get("/api/challenges")).json()["offers"]
    assert [offer["kind"] for offer in offers] == ["trim", "skip", "quiet"]
    skip = {"kind": "skip", "category": "dining"}
    assert (await alice.post("/api/challenges", json=skip)).status_code == 204
    assert (await alice.post("/api/challenges", json=skip)).status_code == 409
    assert (
        await alice.post("/api/challenges", json={"kind": "skip", "category": "housing"})
    ).status_code == 409
    listed = (await alice.get("/api/challenges")).json()
    assert [offer["kind"] for offer in listed["offers"]] == ["trim", "quiet"]
    mine = listed["challenges"][0]
    assert (mine["status"], mine["starts_on"]) == ("running", str(TODAY + timedelta(days=1)))
    path = f"/api/challenges/{mine['id']}"
    assert (await alice.post(f"{path}/settle", json={})).status_code == 422
    assert (await bob.post(f"{path}/settle", json={})).status_code == 404
    assert (await bob.delete(path)).status_code == 404

    # As if it had run over a week in which nothing was bought.
    long_ago = TODAY - timedelta(days=200)
    await db.execute(
        update(ChallengeRow).values(starts_on=long_ago, ends_on=long_ago + timedelta(days=6))
    )
    await db.commit()
    won = (await alice.get("/api/challenges")).json()["challenges"][0]
    assert won["status"] == "won"
    assert won["saved_cents"] == offers[1]["usual_cents"] > 0
    goal = {"name": "Trip", "target_cents": 100_000, "saved_cents": 0, "monthly_cents": 0}
    await alice.post("/api/goals", json=goal)
    goal_id = (await alice.get("/api/goals")).json()["goals"][0]["id"]
    for _ in range(2):
        settled = await alice.post(f"{path}/settle", json={"goal_id": goal_id})
        assert settled.status_code == 204
    goals = (await alice.get("/api/goals")).json()["goals"]
    assert goals[0]["saved_cents"] == won["saved_cents"]
    assert (await alice.delete(path)).status_code == 204
    assert (await alice.get("/api/challenges")).json()["challenges"] == []


async def test_a_goal_of_someone_else_gets_nothing(
    alice: AsyncClient, bob: AsyncClient, db: AsyncSession
) -> None:
    await spend(alice, lunches())
    await alice.post("/api/challenges", json={"kind": "skip", "category": "dining"})
    long_ago = TODAY - timedelta(days=200)
    await db.execute(update(ChallengeRow).values(starts_on=long_ago, ends_on=long_ago))
    await db.commit()
    goal = {"name": "Trip", "target_cents": 100_000, "saved_cents": 0, "monthly_cents": 0}
    await bob.post("/api/goals", json=goal)
    goal_id = (await bob.get("/api/goals")).json()["goals"][0]["id"]
    mine = (await alice.get("/api/challenges")).json()["challenges"][0]
    path = f"/api/challenges/{mine['id']}/settle"
    assert (await alice.post(path, json={"goal_id": goal_id})).status_code == 404
    # Nothing happened, so it can still be settled.
    assert not (await alice.get("/api/challenges")).json()["challenges"][0]["is_settled"]
    assert (await bob.get("/api/goals")).json()["goals"][0]["saved_cents"] == 0


async def test_a_challenge_goes_with_its_category(alice: AsyncClient) -> None:
    games = await make(alice, "Games")
    await spend(alice, lunches())
    item = (await alice.get("/api/transactions")).json()["items"][0]
    await alice.patch(f"/api/transactions/{item['id']}/category", json={"category": games})
    offers = (await alice.get("/api/challenges")).json()["offers"]
    assert games in {offer["category"] for offer in offers}
    await alice.post("/api/challenges", json={"kind": "skip", "category": games})
    assert len((await alice.get("/api/challenges")).json()["challenges"]) == 1
    await alice.delete(f"/api/categories/{games}")
    assert (await alice.get("/api/challenges")).json()["challenges"] == []
