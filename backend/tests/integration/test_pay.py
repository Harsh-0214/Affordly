"""Pay is found by itself, and what the person says always wins."""

from datetime import UTC, date, datetime, timedelta

from httpx import AsyncClient
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from affordly.domain.periods import today_in
from affordly.models import Profile
from tests.integration.test_imports import request

# Everyone signs up in Toronto time.
TODAY = today_in("America/Toronto", datetime.now(UTC))
NAME = "NORTHSHORE DESIGN PAYROLL"


def statement(*rows: tuple[date, str, str]) -> str:
    lines = "".join(f"{day},{name},{amount}\n" for day, name, amount in rows)
    return f"Date,Description,Amount\n{lines}"


def paydays(name: str = NAME, amount: str = "1720.00", start: int = 60, times: int = 5) -> str:
    first = TODAY - timedelta(days=start)
    return statement(*[(first + timedelta(days=14 * n), name, amount) for n in range(times)])


async def bring_in(client: AsyncClient, content: str) -> None:
    response = await client.post("/api/imports", json=request(content))
    assert response.status_code == 200, response.text


async def categories(client: AsyncClient, search: str) -> set[tuple[str, str]]:
    found = await client.get("/api/transactions", params={"search": search, "limit": 100})
    return {(item["category"], item["category_source"]) for item in found.json()["items"]}


async def relabel(client: AsyncClient, search: str, category: str) -> None:
    found = await client.get("/api/transactions", params={"search": search})
    item = found.json()["items"][0]
    changed = await client.patch(
        f"/api/transactions/{item['id']}/category", json={"category": category}
    )
    assert changed.status_code == 200, changed.text


async def test_pay_is_found_and_offered_but_never_filled_in(alice: AsyncClient) -> None:
    assert (await alice.get("/api/pay")).json() == {"sources": [], "offer": None}
    await bring_in(alice, paydays())
    assert await categories(alice, "northshore") == {("pay", "rule")}
    pay = (await alice.get("/api/pay")).json()
    assert pay["offer"] == {
        "name": "NORTHSHORE DESIGN",
        "amount_cents": 172_000,
        "frequency": "biweekly",
        "last_payday": str(TODAY - timedelta(days=4)),
        "next_payday": str(TODAY + timedelta(days=10)),
        "varies": False,
    }
    assert pay["sources"] == [pay["offer"]]
    profile = (await alice.get("/api/profile")).json()
    assert (profile["pay_cents"], profile["pay_frequency"], profile["next_pay_date"]) == (
        None, None, None,
    )  # fmt: skip


async def test_no_is_remembered_until_the_pay_really_changes(alice: AsyncClient) -> None:
    await bring_in(alice, paydays())
    declined = await alice.post("/api/pay/decline", json={"amount_cents": 172_000})
    assert declined.json()["offer"] is None
    assert declined.json()["sources"]
    assert (await alice.get("/api/profile")).json()["pay_cents"] is None

    await alice.post("/api/pay/decline", json={"amount_cents": 150_000})
    assert (await alice.get("/api/pay")).json()["offer"]["amount_cents"] == 172_000
    assert (await alice.post("/api/pay/decline", json={"amount_cents": 0})).status_code == 422


async def test_typed_pay_stays_until_the_person_changes_it(alice: AsyncClient) -> None:
    typed = {"pay_cents": 120_000, "pay_frequency": "biweekly", "next_pay_date": str(TODAY)}
    await alice.patch("/api/profile", json=typed)
    await bring_in(alice, paydays())
    offer = (await alice.get("/api/pay")).json()["offer"]
    assert offer["amount_cents"] == 172_000
    profile = (await alice.get("/api/profile")).json()
    assert {name: profile[name] for name in typed} == typed

    await alice.patch("/api/profile", json={"pay_cents": offer["amount_cents"]})
    assert (await alice.get("/api/pay")).json()["offer"] is None


async def test_other_money_in_sticks_for_that_employer(alice: AsyncClient) -> None:
    await bring_in(alice, paydays())
    before = (await alice.get("/api/insights/months")).json()
    await relabel(alice, "northshore", "income")
    assert {category for category, _ in await categories(alice, "northshore")} == {"income"}
    after = (await alice.get("/api/insights/months")).json()
    assert (after["in_cents"], after["out_cents"]) == (before["in_cents"], before["out_cents"])
    assert (await alice.get("/api/pay")).json()["sources"] == []

    await bring_in(alice, statement((TODAY, NAME, "1720.00")))
    assert {category for category, _ in await categories(alice, "northshore")} == {"income"}


async def test_calling_a_deposit_pay_teaches_later_imports(alice: AsyncClient) -> None:
    first = TODAY - timedelta(days=30)
    await bring_in(alice, statement((first, "ZORBLAX 88", "640.00")))
    assert await categories(alice, "zorblax") == {("income", "rule")}
    await relabel(alice, "zorblax", "pay")
    await bring_in(alice, statement((first + timedelta(days=9), "ZORBLAX 88", "710.00")))
    assert {category for category, _ in await categories(alice, "zorblax")} == {"pay"}
    [source] = (await alice.get("/api/pay")).json()["sources"]
    assert (source["name"], source["frequency"], source["varies"]) == ("ZORBLAX", None, True)


async def test_pay_is_private(alice: AsyncClient, bob: AsyncClient, client: AsyncClient) -> None:
    await bring_in(alice, paydays())
    assert (await bob.get("/api/pay")).json() == {"sources": [], "offer": None}
    await bob.post("/api/pay/decline", json={"amount_cents": 172_000})
    assert (await alice.get("/api/pay")).json()["offer"]
    assert (await client.get("/api/pay")).status_code == 401
    assert (await client.post("/api/pay/decline", json={"amount_cents": 1})).status_code == 401


async def test_the_demo_is_paid_and_has_nothing_to_ask(client: AsyncClient) -> None:
    await client.post("/api/demo", json={})
    pay = (await client.get("/api/pay")).json()
    assert [source["name"] for source in pay["sources"]] == ["NORTHSHORE DESIGN"]
    assert pay["offer"] is None
    profile = (await client.get("/api/profile")).json()
    assert profile["work_status"] == "full_time"
    assert profile["next_pay_date"] == pay["sources"][0]["next_payday"]


# Work status.


async def test_work_status_is_optional_and_checked(alice: AsyncClient) -> None:
    assert (await alice.get("/api/profile")).json()["work_status"] is None
    for status in (
        "full_time", "part_time", "casual", "self_employed", "student", "on_leave", "retired",
    ):  # fmt: skip
        saved = (await alice.patch("/api/profile", json={"work_status": status})).json()
        assert saved["work_status"] == status
        # Only being between jobs explains having no pay. Everyone else is still asked.
        assert saved["monthly_income_cents"] is None
    assert (await alice.patch("/api/profile", json={"work_status": "lazy"})).status_code == 422
    cleared = await alice.patch("/api/profile", json={"work_status": None})
    assert cleared.json()["work_status"] is None


async def between_jobs(client: AsyncClient, cash: int) -> None:
    rows = [
        (TODAY - timedelta(days=30 * n + d), name, amount)
        for n in range(3)
        for d, name, amount in ((2, "MAPLEVIEW RENT", "-900.00"), (5, "CINEPLEX", "-200.00"))
    ]
    await bring_in(client, statement(*rows))
    await client.patch("/api/profile", json={"work_status": "between_jobs", "cash_cents": cash})


async def ask(client: AsyncClient, cents: int) -> dict[str, object]:
    question = {"item": "Boots", "price_cents": cents}
    body: dict[str, object] = (await client.post("/api/affordability", json=question)).json()
    return body


async def test_between_jobs_gets_a_real_answer(alice: AsyncClient) -> None:
    await between_jobs(alice, 900_000)
    assert (await alice.get("/api/profile")).json()["monthly_income_cents"] == 0

    yes = await ask(alice, 10_000)
    assert (yes["status"], yes["verdict"]) == ("answered", "yes")
    no = await ask(alice, 5_000_000)
    assert (no["verdict"], no["reason"], no["afford_date"]) == ("no", "nothing_left_over", None)
    for answer in (yes, no):
        assert "payday" not in str(answer["explanation"])
        working = answer["working"]
        assert isinstance(working, dict)
        assert working["next_payday"] is None
        assert working["through"] == str(TODAY + timedelta(days=30))
        assert working["until_payday_cents"] > 0

    upcoming = (await alice.get("/api/upcoming")).json()
    assert upcoming["missing"] == []
    assert upcoming["safe"]["next_payday"] is None

    asked = await alice.post("/api/ask", json={"question": "What can I spend?"})
    assert "for the next 30 days" in asked.text
    assert "payday" not in asked.text


async def test_between_jobs_is_only_asked_for_what_is_still_missing(alice: AsyncClient) -> None:
    await bring_in(alice, statement((TODAY, "TIM HORTONS", "-4.50")))
    await alice.patch("/api/profile", json={"work_status": "between_jobs"})
    assert (await ask(alice, 100))["missing"] == ["cash"]
    await alice.patch("/api/profile", json={"work_status": "retired"})
    assert (await ask(alice, 100))["missing"] == ["pay", "payday", "cash"]


async def test_benefits_typed_between_jobs_are_used_like_pay(alice: AsyncClient) -> None:
    await between_jobs(alice, 900_000)
    benefits = {"pay_cents": 120_000, "pay_frequency": "biweekly"}
    saved = (await alice.patch("/api/profile", json=benefits)).json()
    assert saved["monthly_income_cents"] == 260_000
    assert (await ask(alice, 100))["missing"] == ["payday"]
    await alice.patch("/api/profile", json={"next_pay_date": str(TODAY)})
    working = (await ask(alice, 100))["working"]
    assert isinstance(working, dict)
    assert working["next_payday"] == str(TODAY + timedelta(days=14))


async def test_between_jobs_gets_a_sensible_budget_and_kind_tips(alice: AsyncClient) -> None:
    await between_jobs(alice, 900_000)
    budget = (await alice.get("/api/budget")).json()["budget"]
    assert budget["income_cents"] == 0
    targets = {line["category"]: line["target_cents"] for line in budget["lines"]}
    # The rent is kept whole, and fun is trimmed by half at most.
    assert targets == {"housing": 90_000, "entertainment": 10_000}
    assert budget["is_trimmed"]
    tips = (await alice.get("/api/insights/overview")).json()["insights"]["tips"]
    assert "overspending" not in {tip["kind"] for tip in tips}


async def said_so(db: AsyncSession, days_ago: int | None) -> None:
    """Pretend they told us about their work some days ago, or before we kept track."""
    day = None if days_ago is None else TODAY - timedelta(days=days_ago)
    await db.execute(update(Profile).values(work_status_on=day))
    await db.commit()


async def test_losing_a_job_does_not_bring_an_offer_of_its_pay(
    alice: AsyncClient, bob: AsyncClient
) -> None:
    await bring_in(alice, paydays())
    await alice.patch("/api/profile", json={"work_status": "between_jobs"})
    # The statements can also come in after.
    await bob.patch("/api/profile", json={"work_status": "between_jobs"})
    await bring_in(bob, paydays())
    for person in (alice, bob):
        pay = (await person.get("/api/pay")).json()
        assert pay["sources"]
        assert pay["offer"] is None


async def test_a_new_job_is_offered_even_at_the_old_pay(
    alice: AsyncClient, db: AsyncSession
) -> None:
    await bring_in(alice, paydays(start=88, times=4))
    await alice.patch("/api/profile", json={"work_status": "between_jobs"})
    await said_so(db, 40)
    first = TODAY - timedelta(days=17)
    new = [(first + timedelta(days=14 * n), "KESTREL PAY", "1720.00") for n in (0, 1)]
    await bring_in(alice, statement(*new))
    assert (await alice.get("/api/pay")).json()["offer"]["name"] == "KESTREL"


async def test_the_day_is_kept_only_when_the_status_changes(
    alice: AsyncClient, db: AsyncSession
) -> None:
    async def told_on() -> date | None:
        return await db.scalar(select(Profile.work_status_on))

    await alice.patch("/api/profile", json={"work_status": "between_jobs"})
    assert await told_on() == TODAY
    await said_so(db, 20)
    await alice.patch("/api/profile", json={"work_status": "between_jobs", "cash_cents": 5})
    assert await told_on() == TODAY - timedelta(days=20)
    await alice.patch("/api/profile", json={"work_status": None})
    assert await told_on() == TODAY


async def test_older_profiles_behave_as_before(alice: AsyncClient, db: AsyncSession) -> None:
    await alice.patch("/api/profile", json={"work_status": "between_jobs"})
    await said_so(db, None)
    await bring_in(alice, paydays())
    assert (await alice.get("/api/pay")).json()["offer"]
    # A no without a name covers everyone.
    declined = await alice.post("/api/pay/decline", json={"amount_cents": 172_000})
    assert declined.json()["offer"] is None


async def test_not_now_is_about_one_employer(alice: AsyncClient) -> None:
    await bring_in(alice, paydays())
    no = {"amount_cents": 172_000, "name": "NORTHSHORE DESIGN"}
    assert (await alice.post("/api/pay/decline", json=no)).json()["offer"] is None
    await alice.post("/api/pay/decline", json={**no, "name": "KESTREL"})
    assert (await alice.get("/api/pay")).json()["offer"]["name"] == "NORTHSHORE DESIGN"


async def test_goals_can_wait_between_jobs(alice: AsyncClient) -> None:
    assert (await alice.get("/api/goals")).json()["has_no_pay_for_now"] is False
    await alice.patch("/api/profile", json={"work_status": "between_jobs"})
    assert (await alice.get("/api/goals")).json()["has_no_pay_for_now"] is True
