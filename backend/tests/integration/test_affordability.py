from httpx import AsyncClient

from tests.integration.test_imports import request


async def ask(client: AsyncClient, **question: object) -> dict[str, object]:
    response = await client.post("/api/affordability", json=question)
    assert response.status_code == 200, response.text
    body: dict[str, object] = response.json()
    return body


async def test_a_missing_price_is_asked_for_and_never_guessed(alice: AsyncClient) -> None:
    assert await ask(alice, item="iPhone 15") == {"status": "needs_price"}


async def test_missing_details_are_listed(alice: AsyncClient) -> None:
    answer = await ask(alice, item="bike", price_cents=90_000)
    assert answer == {
        "status": "needs_details",
        "missing": ["spending", "pay", "payday", "cash"],
    }
    await alice.post("/api/imports", json=request())
    await alice.patch("/api/profile", json={"pay_cents": 200_000, "pay_frequency": "monthly"})
    answer = await ask(alice, item="a $900 bike")
    assert answer["missing"] == ["payday", "cash"]


async def test_demo_gives_each_answer(client: AsyncClient) -> None:
    await client.post("/api/demo", json={})
    cheap = await ask(client, item="coffee for $2")
    assert (cheap["verdict"], cheap["price_cents"]) == ("yes", 200)
    bike = await ask(client, item="bike", price_cents=260_000)
    assert bike["verdict"] == "not_yet"
    assert bike["afford_date"]
    car = await ask(client, item="car", price_cents=9_000_000)
    assert car["verdict"] == "no"


async def test_every_reference_in_the_explanation_has_a_fact(client: AsyncClient) -> None:
    await client.post("/api/demo", json={})
    for price in (200, 260_000, 9_000_000):
        explanation = (await ask(client, item="thing", price_cents=price))["explanation"]
        assert isinstance(explanation, dict)
        used = {part["fact"] for part in explanation["segments"] if part["fact"]}
        assert used
        assert used == {fact["id"] for fact in explanation["facts"]}
        assert not any(c.isdigit() for part in explanation["segments"] for c in part["text"] or "")


async def test_answers_use_only_your_own_money(alice: AsyncClient, bob: AsyncClient) -> None:
    await alice.post("/api/imports", json=request())
    await alice.patch("/api/profile", json={"cash_cents": 1, "pay_cents": 1})
    answer = await ask(bob, item="bike", price_cents=100)
    assert answer["missing"] == ["spending", "pay", "payday", "cash"]


async def test_the_default_cushion_covers_rent_that_is_not_sorted_yet(alice: AsyncClient) -> None:
    rows = "".join(f"2026-{m:02d}-{d},RENT TO J DOE,-700.00\n" for m in (9, 10) for d in ("01", 30))
    content = f"Date,Description,Amount\n{rows}"
    await alice.post("/api/imports", json=request(content))
    await alice.patch(
        "/api/profile",
        json={
            "pay_cents": 200_000,
            "pay_frequency": "biweekly",
            "next_pay_date": "2026-11-05",
            "cash_cents": 150_000,
        },
    )
    answer = await alice.post("/api/affordability", json={"item": "Chair", "price_cents": 20_000})
    assert answer.json()["working"]["cushion_cents"] == 140_000
    assert answer.json()["verdict"] != "yes"
