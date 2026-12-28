from httpx import AsyncClient

XEQT = {
    "symbol": "xeqt",
    "name": "iShares Core Equity ETF",
    "quantity": "10.5",
    "value_cents": 39_375,
    "cost_cents": 30_000,
}
CASH = {"symbol": "CASH", "value_cents": 625}


def body(*holdings: dict[str, object], **changes: object) -> dict[str, object]:
    return {
        "account_name": "TFSA",
        "account_kind": "tfsa",
        "holdings": list(holdings),
        **changes,
    }


async def test_holdings_set_the_balance_and_are_replaced_together(alice: AsyncClient) -> None:
    assert (await alice.put("/api/investments", json=body(XEQT, CASH))).status_code == 204
    [account] = (await alice.get("/api/investments")).json()["accounts"]
    assert account["balance_cents"] == 40_000
    assert [(h["symbol"], h["quantity"]) for h in account["holdings"]] == [
        ("XEQT", 10.5),
        ("CASH", None),
    ]
    assert (await alice.get("/api/accounts")).json()["owned_cents"] == 40_000

    await alice.put("/api/investments", json=body(CASH))
    [account] = (await alice.get("/api/investments")).json()["accounts"]
    assert [h["symbol"] for h in account["holdings"]] == ["CASH"]


async def test_bad_holdings_are_refused(alice: AsyncClient) -> None:
    await alice.post(
        "/api/accounts", json={"name": "Chequing", "kind": "chequing", "balance_cents": 1}
    )
    for bad in (
        body(CASH, CASH),
        body(CASH, account_kind="chequing"),
        body(CASH, account_name="Chequing"),
        body({"symbol": "<b>", "value_cents": 1}),
        body({"symbol": "A", "value_cents": -1}),
    ):
        assert (await alice.put("/api/investments", json=bad)).status_code == 422


async def test_holdings_are_private(alice: AsyncClient, bob: AsyncClient) -> None:
    await alice.put("/api/investments", json=body(XEQT))
    assert (await bob.get("/api/investments")).json() == {"accounts": [], "history": []}
    await bob.put("/api/investments", json=body(CASH))
    [account] = (await alice.get("/api/investments")).json()["accounts"]
    assert account["holdings"][0]["symbol"] == "XEQT"
