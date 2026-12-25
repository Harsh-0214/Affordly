import asyncio
import uuid
from datetime import date
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, ConfigDict, Field

from affordly.ai.assistant import AssistantFailed
from affordly.api.assistant import AllowedAssistant
from affordly.api.fields import MonthText, ShortName
from affordly.auth import CurrentUser, Session
from affordly.domain.categories import Category, CategorySource
from affordly.domain.periods import Month
from affordly.domain.statements import (
    DATE_FORMATS,
    MAX_CHARS,
    ColumnMap,
    ParsedStatement,
    StatementError,
    Suggestion,
    parse_statement,
    read_table,
    suggest_mapping,
)
from affordly.errors import AppError
from affordly.rate_limit import limit_by_person
from affordly.services import ledger
from affordly.services.assistant import sort_merchants, unsorted_merchants
from affordly.services.snapshot import today_for

router = APIRouter()

type AccountKind = Literal["chequing", "savings", "credit_card"]
type StatementText = Annotated[str, Field(min_length=1, max_length=MAX_CHARS)]
type ColumnIndex = Annotated[int, Field(ge=0, lt=40)]


class PreviewRequest(BaseModel):
    content: StatementText


class DateFormatOption(BaseModel):
    value: str
    label: str


class Preview(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    columns: list[str]
    sample: list[list[str]]
    row_count: int
    has_header: bool
    date_column: int | None
    description_column: int | None
    amount_column: int | None
    out_column: int | None
    in_column: int | None
    positive_is_spending: bool
    date_formats: list[DateFormatOption]


class Mapping(BaseModel):
    has_header: bool
    date_column: ColumnIndex
    description_column: ColumnIndex
    date_format: str = Field(max_length=20)
    amount_column: ColumnIndex | None = None
    out_column: ColumnIndex | None = None
    in_column: ColumnIndex | None = None
    positive_is_spending: bool = False


class ImportRequest(BaseModel):
    content: StatementText
    mapping: Mapping
    account_name: ShortName
    account_kind: AccountKind


class ImportSummary(BaseModel):
    added: int
    duplicates: int
    unsorted: int
    skipped_lines: list[int]
    first_date: date
    last_date: date


class AccountRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    kind: AccountKind
    transaction_count: int


class TransactionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    account_id: uuid.UUID
    posted_on: date
    description: str
    amount_cents: int
    category: Category
    category_source: CategorySource


class TransactionList(BaseModel):
    items: list[TransactionRead]
    total: int


class CategoryUpdate(BaseModel):
    category: Category


class CategoryUpdated(BaseModel):
    updated: int


def _preview(content: str) -> Suggestion:
    return suggest_mapping(read_table(content))


def _parse(content: str, mapping: Mapping, today: date) -> ParsedStatement:
    return parse_statement(read_table(content), ColumnMap(**mapping.model_dump()), today)


@router.post(
    "/imports/preview",
    tags=["imports"],
    dependencies=[Depends(limit_by_person("import", "60 per 10 minutes"))],
)
async def preview_import(body: PreviewRequest, _: CurrentUser) -> Preview:
    try:
        suggestion = await asyncio.to_thread(_preview, body.content)
    except StatementError as exc:
        raise AppError(422, "unreadable_file", str(exc)) from exc
    return Preview.model_validate(
        {
            **vars(suggestion),
            "date_formats": [
                DateFormatOption(value=value, label=DATE_FORMATS[value])
                for value in suggestion.date_formats or DATE_FORMATS
            ],
        }
    )


@router.post(
    "/imports",
    tags=["imports"],
    dependencies=[Depends(limit_by_person("import", "60 per 10 minutes"))],
)
async def import_statement(
    body: ImportRequest, user: CurrentUser, session: Session
) -> ImportSummary:
    try:
        parsed = await asyncio.to_thread(_parse, body.content, body.mapping, today_for(user))
    except StatementError as exc:
        raise AppError(422, "unreadable_file", str(exc)) from exc
    if not parsed.rows:
        raise AppError(
            422, "nothing_to_import", "No rows could be read with those columns. Check them again."
        )
    account = await ledger.find_or_create_account(
        session, user.id, body.account_name, body.account_kind
    )
    result = await ledger.add_rows(session, user.id, account, parsed.rows)
    await session.commit()
    days = [row.posted_on for row in parsed.rows]
    return ImportSummary(
        added=result.added,
        duplicates=result.duplicates,
        unsorted=result.unsorted,
        skipped_lines=parsed.skipped_lines[:20],
        first_date=min(days),
        last_date=max(days),
    )


@router.get("/accounts", tags=["transactions"])
async def list_accounts(user: CurrentUser, session: Session) -> list[AccountRead]:
    accounts = await ledger.list_accounts(session, user.id)
    counts = await ledger.count_by_account(session, user.id)
    return [
        AccountRead(
            id=account.id,
            name=account.name,
            kind=account.kind,
            transaction_count=counts.get(account.id, 0),
        )
        for account in accounts
    ]


@router.delete("/accounts/{account_id}", tags=["transactions"], status_code=204)
async def remove_account(account_id: uuid.UUID, user: CurrentUser, session: Session) -> None:
    """Removes the account and every transaction in it, so a bad import can be undone."""
    await ledger.remove_account(session, user.id, account_id)
    await session.commit()


@router.get("/transactions", tags=["transactions"])
async def list_transactions(
    user: CurrentUser,
    session: Session,
    month: MonthText | None = None,
    category: Category | None = None,
    search: Annotated[str | None, Query(max_length=80, pattern=r"^[^\x00]*$")] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0, le=100_000)] = 0,
) -> TransactionList:
    page = await ledger.list_transactions(
        session,
        user.id,
        month=Month.parse(month) if month else None,
        category=category,
        search=search,
        limit=limit,
        offset=offset,
    )
    return TransactionList(
        items=[TransactionRead.model_validate(item) for item in page.items], total=page.total
    )


@router.post("/transactions/sort-with-ai", tags=["transactions"])
async def sort_with_ai(
    user: CurrentUser, session: Session, assistant: AllowedAssistant
) -> CategoryUpdated:
    """Sends only merchant names the rules did not recognise."""
    merchants = await unsorted_merchants(session, user.id)
    await session.commit()
    if not merchants:
        return CategoryUpdated(updated=0)
    try:
        updated = await sort_merchants(session, user.id, assistant, merchants)
    except AssistantFailed as exc:
        raise AppError(
            502, "ai_failed", "The AI helper did not answer. Try again, or sort them yourself."
        ) from exc
    await session.commit()
    return CategoryUpdated(updated=updated)


@router.patch("/transactions/{transaction_id}/category", tags=["transactions"])
async def set_category(
    transaction_id: uuid.UUID, body: CategoryUpdate, user: CurrentUser, session: Session
) -> CategoryUpdated:
    updated = await ledger.set_category(session, user.id, transaction_id, body.category)
    await session.commit()
    return CategoryUpdated(updated=updated)
