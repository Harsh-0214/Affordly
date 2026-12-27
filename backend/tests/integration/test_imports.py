import asyncio

from httpx import AsyncClient

CSV = """Date,Description,Amount
2026-02-03,TIM HORTONS #12,-4.50
2026-03-01,TIM HORTONS #99,-4.50
2026-03-01,TIM HORTONS #99,-4.50
2026-03-02,KESTREL & CO,-46.50
2026-03-15,NORTHSHORE PAYROLL,2000.00
not a date,BROKEN,-1.00
"""
MAPPING = {
    "has_header": True,
    "date_column": 0,
    "description_column": 1,
    "amount_column": 2,
    "date_format": "%Y-%m-%d",
}


def request(content: str = CSV, account: str = "Chequing") -> dict[str, object]:
    return {
        "content": content,
        "mapping": MAPPING,
        "account_name": account,
        "account_kind": "chequing",
    }


async def test_preview_suggests_a_mapping_and_saves_nothing(alice: AsyncClient) -> None:
    preview = (await alice.post("/api/imports/preview", json={"content": CSV})).json()
    assert preview["columns"] == ["Date", "Description", "Amount"]
    assert preview["row_count"] == 6
    assert preview["date_formats"][0]["value"] == "%Y-%m-%d"
    assert (await alice.get("/api/transactions")).json()["total"] == 0


async def test_import_then_reimport_skips_duplicates(alice: AsyncClient) -> None:
    first = (await alice.post("/api/imports", json=request())).json()
    assert (first["added"], first["duplicates"], first["unsorted"]) == (5, 0, 1)
    assert first["skipped_lines"] == [7]

    longer = CSV + "2026-03-20,BOOK CITY,-12.00\n"
    second = (await alice.post("/api/imports", json=request(longer))).json()
    assert (second["added"], second["duplicates"]) == (1, 5)
    assert (await alice.get("/api/transactions")).json()["total"] == 6


async def test_the_same_rows_in_another_account_are_not_duplicates(alice: AsyncClient) -> None:
    await alice.post("/api/imports", json=request())
    other = (await alice.post("/api/imports", json=request(account="Savings"))).json()
    assert other["added"] == 5


async def test_a_corrected_category_is_applied_everywhere_and_remembered(
    alice: AsyncClient,
) -> None:
    await alice.post("/api/imports", json=request())
    page = (await alice.get("/api/transactions", params={"search": "tim"})).json()
    changed = await alice.patch(
        f"/api/transactions/{page['items'][0]['id']}/category", json={"category": "giving"}
    )
    assert changed.json() == {"updated": 3, "scope": "shop", "others": 0, "had_rule": False}

    new_file = "Date,Description,Amount\n2026-04-02,TIM HORTONS #7 OTTAWA ON,-3.00\n"
    await alice.post("/api/imports", json=request(new_file))
    april = (await alice.get("/api/transactions", params={"month": "2026-04"})).json()
    assert (april["items"][0]["category"], april["items"][0]["category_source"]) == (
        "giving",
        "user",
    )


async def test_filters_treat_wildcards_as_plain_text(alice: AsyncClient) -> None:
    await alice.post("/api/imports", json=request())
    assert (await alice.get("/api/transactions", params={"search": "%"})).json()["total"] == 0
    dining = await alice.get("/api/transactions", params={"category": "dining"})
    assert dining.json()["total"] == 3
    assert (await alice.get("/api/transactions", params={"month": "2026-99"})).status_code == 422


async def test_files_that_are_not_statements_get_a_plain_message(alice: AsyncClient) -> None:
    for content in ("%PDF-1.7,a,b", "hello"):
        response = await alice.post("/api/imports/preview", json={"content": content})
        assert response.status_code == 422
        assert response.json()["error"]["code"] == "unreadable_file"
    wrong = request()
    wrong["mapping"] = {**MAPPING, "date_column": 1}
    response = await alice.post("/api/imports", json=wrong)
    assert response.json()["error"]["code"] == "nothing_to_import"


async def test_account_numbers_are_never_stored(alice: AsyncClient) -> None:
    content = "Date,Description,Amount\n2026-03-01,TFR TO 4500 1234 5678 9012,-20.00\n"
    await alice.post("/api/imports", json=request(content))
    item = (await alice.get("/api/transactions")).json()["items"][0]
    assert item["description"] == "TFR TO [number]"


async def test_overview_is_empty_then_useful(alice: AsyncClient) -> None:
    assert (await alice.get("/api/insights/overview")).json() == {"insights": None}
    await alice.post("/api/imports", json=request())
    insights = (await alice.get("/api/insights/overview")).json()["insights"]
    assert insights["comparison"]["month"] == "2026-03"
    assert insights["comparison"]["current_cents"] == 5550
    assert insights["comparison"]["previous_cents"] == 450
    assert insights["unsorted_count"] == 1


async def test_null_characters_do_not_break_anything(alice: AsyncClient) -> None:
    content = CSV.replace("KESTREL", "KES\u0000TREL")
    assert (await alice.post("/api/imports", json=request(content))).status_code in {200, 422}
    search = await alice.get("/api/transactions", params={"search": "a\u0000"})
    assert search.status_code == 422


async def test_removing_an_account_undoes_a_bad_import(
    alice: AsyncClient, bob: AsyncClient
) -> None:
    await alice.post("/api/imports", json=request())
    await alice.post("/api/imports", json=request(account="Savings"))
    accounts = (await alice.get("/api/accounts")).json()["accounts"]
    assert [(a["name"], a["transaction_count"]) for a in accounts] == [
        ("Chequing", 5),
        ("Savings", 5),
    ]
    path = f"/api/accounts/{accounts[0]['id']}"
    assert (await bob.delete(path)).status_code == 404
    assert (await alice.delete(path)).status_code == 204
    assert (await alice.get("/api/transactions")).json()["total"] == 5
    assert (await alice.delete(path)).status_code == 404

    again = (await alice.post("/api/imports", json=request())).json()
    assert again["added"] == 5


async def test_two_imports_at_once_share_one_new_account(alice: AsyncClient) -> None:
    results = await asyncio.gather(*(alice.post("/api/imports", json=request()) for _ in range(4)))
    assert [r.status_code for r in results] == [200] * 4
    assert sum(r.json()["added"] for r in results) == 5
    assert len((await alice.get("/api/accounts")).json()["accounts"]) == 1


async def test_a_check_shows_money_out_and_in_and_saves_nothing(alice: AsyncClient) -> None:
    body = {"content": CSV, "mapping": MAPPING}
    check = (await alice.post("/api/imports/check", json=body)).json()
    assert (check["out_cents"], check["in_cents"], check["row_count"]) == (60_00, 2000_00, 5)
    assert (check["first_date"], check["last_date"]) == ("2026-02-03", "2026-03-15")
    assert check["skipped_lines"] == [7]
    assert check["rows"][0]["amount_cents"] == -4_50
    assert (await alice.get("/api/transactions")).json()["total"] == 0

    body["mapping"] = {**MAPPING, "positive_is_spending": True}
    swapped = (await alice.post("/api/imports/check", json=body)).json()
    assert (swapped["out_cents"], swapped["in_cents"]) == (2000_00, 60_00)

    body["mapping"] = {**MAPPING, "date_column": 1}
    refused = await alice.post("/api/imports/check", json=body)
    assert refused.json()["error"]["code"] == "nothing_to_import"


async def test_transactions_can_be_listed_for_one_account(
    alice: AsyncClient, bob: AsyncClient
) -> None:
    await alice.post("/api/imports", json=request())
    card = "Date,Description,Amount\n2026-04-02,BOOK CITY,-3.00\n"
    await alice.post("/api/imports", json=request(card, account="Visa"))
    accounts = (await alice.get("/api/accounts")).json()["accounts"]
    visa = next(account["id"] for account in accounts if account["name"] == "Visa")
    page = (await alice.get("/api/transactions", params={"account_id": visa})).json()
    assert [item["description"] for item in page["items"]] == ["BOOK CITY"]
    theirs = await bob.get("/api/transactions", params={"account_id": visa})
    assert theirs.json()["total"] == 0


async def test_a_statement_balance_is_used_only_when_it_is_newer(alice: AsyncClient) -> None:
    async def send(cents: int, as_of: str) -> tuple[bool, int, str]:
        body = {**request(), "balance": {"cents": cents, "as_of": as_of}}
        summary = (await alice.post("/api/imports", json=body)).json()
        account = (await alice.get("/api/accounts")).json()["accounts"][0]
        return summary["balance_updated"], account["balance_cents"], account["balance_updated_on"]

    assert await send(50_000, "2026-03-15") == (True, 50_000, "2026-03-15")
    assert await send(10_000, "2026-02-15") == (False, 50_000, "2026-03-15")
    assert await send(99_999, "2099-01-01") == (False, 50_000, "2026-03-15")
    assert await send(60_000, "2026-04-15") == (True, 60_000, "2026-04-15")


async def test_the_list_adds_up_what_matches_the_filters(alice: AsyncClient) -> None:
    await alice.post("/api/imports", json=request())
    everything = (await alice.get("/api/transactions", params={"limit": 1})).json()
    assert (everything["out_cents"], everything["in_cents"]) == (6_000, 200_000)
    coffee = (await alice.get("/api/transactions", params={"search": "tim"})).json()
    assert (coffee["out_cents"], coffee["in_cents"]) == (1_350, 0)


async def test_an_account_shows_where_a_statement_is_missing(alice: AsyncClient) -> None:
    rows = [f"2026-{m:02}-{d:02},SHOP,-1.00" for m in (1, 3) for d in range(1, 29)]
    await alice.post("/api/imports", json=request("Date,Description,Amount\n" + "\n".join(rows)))
    account = (await alice.get("/api/accounts")).json()["accounts"][0]
    assert account["gaps"] == [{"first_day": "2026-01-29", "last_day": "2026-02-28"}]
