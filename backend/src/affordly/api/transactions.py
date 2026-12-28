import asyncio
import uuid
from collections import defaultdict
from collections.abc import Sequence
from datetime import date
from typing import Annotated, Literal, Self

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from affordly.ai.assistant import AssistantFailed
from affordly.api.assistant import AllowedAssistant
from affordly.api.fields import (
    MAX_AMOUNT_CENTS,
    AnyCategory,
    Cents,
    MonthText,
    PositiveCents,
    RecentDate,
    ShortName,
)
from affordly.auth import CurrentUser, Session
from affordly.domain.accounts import AccountKind
from affordly.domain.categories import Category, CategorySource
from affordly.domain.ledger import Rating
from affordly.domain.periods import Month
from affordly.domain.sides import Side
from affordly.domain.splits import MAX_PARTS, owed_part, own_part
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
from affordly.models import Transaction, User
from affordly.rate_limit import limit_by_person
from affordly.services import bulk, ledger, sides, splits
from affordly.services.accounts import use_statement_balance
from affordly.services.assistant import sort_merchants, unsorted_merchants
from affordly.services.bulk import MAX_IDS
from affordly.services.categories import check_category
from affordly.services.refunds import refunds_of
from affordly.services.sides import load_judge
from affordly.services.snapshot import today_for

router = APIRouter()

# A year of statements for several accounts is dozens of files, each previewed, checked and saved.
IMPORT_RATE = "400 per 10 minutes"
MAX_CHECK_ROWS = 500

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


class CheckRequest(BaseModel):
    content: StatementText
    mapping: Mapping


class CheckedRow(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    posted_on: date
    description: str
    amount_cents: int


class ImportCheck(BaseModel):
    """How a file will be read, before anything is saved. Money out is a positive number here."""

    row_count: int
    out_cents: int
    in_cents: int
    first_date: date
    last_date: date
    skipped_lines: list[int]
    rows: list[CheckedRow]


class StatementBalance(BaseModel):
    """The balance a statement ends on. For a card, this is what is owed."""

    cents: Cents
    as_of: RecentDate


class ImportRequest(CheckRequest):
    account_name: ShortName
    account_kind: AccountKind
    balance: StatementBalance | None = None


class ImportSummary(BaseModel):
    added: int
    duplicates: int
    unsorted: int
    replaced: int
    skipped_lines: list[int]
    first_date: date
    last_date: date
    balance_updated: bool


class PartRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    amount_cents: int
    category: AnyCategory
    owed_by: str | None
    paid_back_on: date | None


class RefundOfRead(BaseModel):
    """The person returned it. Without a day it came back, the money is still on its way."""

    model_config = ConfigDict(from_attributes=True)

    amount_cents: int
    refunded_on: date | None


class TransactionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    account_id: uuid.UUID
    posted_on: date
    description: str
    amount_cents: int
    category: AnyCategory
    category_source: CategorySource
    is_manual: bool
    verdict: Rating | None
    """What the person said about this very purchase."""
    side: Side | None = None
    """What it counts as. None for money that came in or only moved."""
    refund: RefundOfRead | None = None
    parts: list[PartRead] = []
    """Empty unless the purchase was split. The parts then say what it was for."""


class TransactionList(BaseModel):
    items: list[TransactionRead]
    total: int
    out_cents: int
    in_cents: int


class UnsortedShopRead(BaseModel):
    """A shop we do not know. Setting the category of the one transaction settles all of them."""

    model_config = ConfigDict(from_attributes=True)

    transaction_id: uuid.UUID
    description: str
    count: int
    out_cents: int
    last_on: date
    suggested: AnyCategory | None


class SharedWordRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    text: str
    shops: int


class UnsortedList(BaseModel):
    shops: list[UnsortedShopRead]
    shared_words: list[SharedWordRead]
    """Words that several of these shops say, so one rule could sort them together."""


class TransactionInput(BaseModel):
    """Something typed in by hand. A negative amount is money out."""

    account_id: uuid.UUID
    posted_on: RecentDate
    description: ShortName
    amount_cents: Annotated[int, Field(ge=-MAX_AMOUNT_CENTS, le=MAX_AMOUNT_CENTS)]
    category: AnyCategory | None = None
    """Leave this out to have it sorted automatically."""

    @field_validator("amount_cents")
    @classmethod
    def not_zero(cls, cents: int) -> int:
        if cents == 0:
            raise ValueError("Enter an amount above zero.")
        return cents


class CategoryUpdate(BaseModel):
    category: AnyCategory
    scope: Literal["one", "shop"] | None = None
    """Leave this out to change the whole shop the first time, and only this one after that."""


class CategoryUpdated(BaseModel):
    updated: int


class CategoryChanged(CategoryUpdated):
    model_config = ConfigDict(from_attributes=True)

    scope: Literal["one", "shop"]
    others: int
    """After changing only one: how many more from the same shop could follow."""
    had_rule: bool
    """A text rule had sorted it, and still sorts the rest."""


type SearchText = Annotated[str, Field(max_length=80, pattern=r"^[^\x00]*$")]


class PickFilter(BaseModel):
    """The same filters the list of transactions takes."""

    month: MonthText | None = None
    category: AnyCategory | None = None
    account_id: uuid.UUID | None = None
    search: SearchText | None = None
    side: Side | None = None


class Picked(BaseModel):
    """Either exact `ids`, or everything that fits a `filter` apart from `except_ids`."""

    ids: Annotated[list[uuid.UUID], Field(min_length=1, max_length=MAX_IDS)] | None = None
    filter: PickFilter | None = None
    except_ids: Annotated[list[uuid.UUID], Field(max_length=MAX_IDS)] = []
    expected: Annotated[int, Field(ge=0)] | None = None
    """How many fit the filter on the person's screen, before taking out `except_ids`."""

    @model_validator(mode="after")
    def one_way_to_pick(self) -> Self:
        if (self.ids is None) == (self.filter is None):
            raise ValueError("Send either ids or a filter.")
        if self.filter is not None and self.expected is None:
            raise ValueError("Send how many you expect with a filter.")
        return self

    def rows(self) -> list[uuid.UUID] | bulk.Everything:
        if self.filter is None:
            return self.ids or []
        month = self.filter.month
        return bulk.Everything(
            ledger.TransactionFilter(
                Month.parse(month) if month else None,
                self.filter.category,
                self.filter.account_id,
                self.filter.search,
                self.filter.side,
            ),
            expected=self.expected or 0,
            except_ids=self.except_ids,
        )


class BulkUpdate(Picked):
    category: AnyCategory
    remember_shops: bool = False
    """Also answer for the rest of each shop, now and later."""


class VerdictUpdate(Picked):
    verdict: Rating | None
    """None takes it back."""


class VerdictUpdated(CategoryUpdated):
    model_config = ConfigDict(from_attributes=True)

    merchant: str | None
    """Set when all of them are from one shop."""
    others: int
    """How many more purchases there would follow an answer for the whole shop."""


class BulkUpdated(CategoryUpdated):
    model_config = ConfigDict(from_attributes=True)

    by_hand: int
    """How many of them the person had already put somewhere else themselves."""
    change_id: uuid.UUID
    still_split: int
    """How many split purchases were left as they are."""


class ShopAnswer(BaseModel):
    transaction_id: uuid.UUID
    """Any purchase there. The answer is for the whole shop."""
    category: AnyCategory


class ShopAnswers(BaseModel):
    answers: Annotated[list[ShopAnswer], Field(min_length=1, max_length=MAX_IDS)]


class PartInput(BaseModel):
    """What it was for, or the friend who pays it back."""

    amount_cents: PositiveCents
    category: AnyCategory | None = None
    owed_by: ShortName | None = None

    @model_validator(mode="after")
    def one_or_the_other(self) -> Self:
        if (self.category is None) == (self.owed_by is None):
            raise ValueError("Pick a category, or say who owes you.")
        return self


class SplitInput(BaseModel):
    parts: Annotated[list[PartInput], Field(min_length=1, max_length=MAX_PARTS)]


class DepositRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    posted_on: date
    description: str


class OwedRead(BaseModel):
    id: uuid.UUID
    owed_by: str
    amount_cents: int
    description: str
    posted_on: date
    deposit: DepositRead | None
    """Money that came in and looks like them paying back."""


class OwedList(BaseModel):
    items: list[OwedRead]
    total_cents: int


class PaidBack(BaseModel):
    is_paid_back: bool
    deposit_id: uuid.UUID | None = None
    """The money that settled it, so it stops counting as money you made."""


def _preview(content: str) -> Suggestion:
    return suggest_mapping(read_table(content))


def _parse(content: str, mapping: Mapping, today: date) -> ParsedStatement:
    return parse_statement(read_table(content), ColumnMap(**mapping.model_dump()), today)


async def _read_rows(body: CheckRequest, today: date) -> ParsedStatement:
    try:
        parsed = await asyncio.to_thread(_parse, body.content, body.mapping, today)
    except StatementError as exc:
        raise AppError(422, "unreadable_file", str(exc)) from exc
    if not parsed.rows:
        raise AppError(
            422, "nothing_to_import", "No rows could be read with those columns. Check them again."
        )
    return parsed


@router.post(
    "/imports/preview",
    tags=["imports"],
    dependencies=[Depends(limit_by_person("import", IMPORT_RATE))],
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
    "/imports/check",
    tags=["imports"],
    dependencies=[Depends(limit_by_person("import", IMPORT_RATE))],
)
async def check_import(body: CheckRequest, user: CurrentUser) -> ImportCheck:
    parsed = await _read_rows(body, today_for(user))
    amounts = [row.amount_cents for row in parsed.rows]
    days = [row.posted_on for row in parsed.rows]
    return ImportCheck(
        row_count=len(parsed.rows),
        out_cents=-sum(amount for amount in amounts if amount < 0),
        in_cents=sum(amount for amount in amounts if amount > 0),
        first_date=min(days),
        last_date=max(days),
        skipped_lines=parsed.skipped_lines[:20],
        rows=[CheckedRow.model_validate(row) for row in parsed.rows[:MAX_CHECK_ROWS]],
    )


@router.post(
    "/imports",
    tags=["imports"],
    dependencies=[Depends(limit_by_person("import", IMPORT_RATE))],
)
async def import_statement(
    body: ImportRequest, user: CurrentUser, session: Session
) -> ImportSummary:
    today = today_for(user)
    parsed = await _read_rows(body, today)
    account = await ledger.find_or_create_account(
        session, user.id, body.account_name, body.account_kind
    )
    result = await ledger.add_rows(session, user.id, account, parsed.rows)
    balance = body.balance
    balance_updated = (
        balance is not None
        and balance.as_of <= today
        and await use_statement_balance(session, account, balance.cents, balance.as_of)
    )
    await session.commit()
    days = [row.posted_on for row in parsed.rows]
    return ImportSummary(
        added=result.added,
        duplicates=result.duplicates,
        unsorted=result.unsorted,
        replaced=result.replaced,
        skipped_lines=parsed.skipped_lines[:20],
        first_date=min(days),
        last_date=max(days),
        balance_updated=balance_updated,
    )


async def _read_items(session: Session, items: Sequence[Transaction]) -> list[TransactionRead]:
    ids = [item.id for item in items]
    parts = await splits.parts_of(session, ids)
    refunds = await refunds_of(session, ids)
    judge = await load_judge(session, items[0].user_id) if items else None
    read = []
    for item in items:
        row = TransactionRead.model_validate(item)
        row.parts = [PartRead.model_validate(part) for part in parts[item.id]]
        if judge and item.amount_cents < 0:
            row.side = judge.side(item.merchant_key, item.category, item.verdict)
        if refund := refunds.get(item.id):
            row.refund = RefundOfRead.model_validate(refund)
        read.append(row)
    return read


@router.get("/transactions", tags=["transactions"])
async def list_transactions(
    user: CurrentUser,
    session: Session,
    month: MonthText | None = None,
    category: AnyCategory | None = None,
    account_id: uuid.UUID | None = None,
    search: Annotated[str | None, Query(max_length=80, pattern=r"^[^\x00]*$")] = None,
    side: Side | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0, le=100_000)] = 0,
) -> TransactionList:
    page = await ledger.list_transactions(
        session,
        user.id,
        ledger.TransactionFilter(
            Month.parse(month) if month else None, category, account_id, search, side
        ),
        limit=limit,
        offset=offset,
    )
    return TransactionList(
        items=await _read_items(session, page.items),
        total=page.total,
        out_cents=page.out_cents,
        in_cents=page.in_cents,
    )


async def _save_typed(
    body: TransactionInput, user: User, session: Session, transaction_id: uuid.UUID | None = None
) -> TransactionRead:
    if body.posted_on > today_for(user):
        raise AppError(
            422, "in_the_future", "Pick today or an earlier day. Add coming bills under Accounts."
        )
    if body.category is not None:
        await check_category(session, user.id, body.category)
    entry = ledger.ManualEntry(
        body.account_id, body.posted_on, body.description, body.amount_cents, body.category
    )
    saved = await ledger.save_manual(session, user.id, entry, transaction_id)
    [read] = await _read_items(session, [saved])
    await session.commit()
    return read


@router.post("/transactions", tags=["transactions"], status_code=201)
async def add_transaction(
    body: TransactionInput, user: CurrentUser, session: Session
) -> TransactionRead:
    return await _save_typed(body, user, session)


@router.put("/transactions/{transaction_id}", tags=["transactions"])
async def edit_transaction(
    transaction_id: uuid.UUID, body: TransactionInput, user: CurrentUser, session: Session
) -> TransactionRead:
    """Only for entries typed by hand. The others are what the bank said."""
    return await _save_typed(body, user, session, transaction_id)


@router.delete("/transactions/{transaction_id}", tags=["transactions"], status_code=204)
async def remove_transaction(
    transaction_id: uuid.UUID, user: CurrentUser, session: Session
) -> None:
    await ledger.remove_transaction(session, user.id, transaction_id)
    await session.commit()


@router.get("/transactions/unsorted", tags=["transactions"])
async def list_unsorted(user: CurrentUser, session: Session) -> UnsortedList:
    shops = await ledger.unsorted_shops(session, user.id)
    return UnsortedList(
        shops=[UnsortedShopRead.model_validate(shop) for shop in shops],
        shared_words=[
            SharedWordRead.model_validate(word)
            for word in await ledger.words_worth_a_rule(session, user.id, shops)
        ],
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
) -> CategoryChanged:
    await check_category(session, user.id, body.category)
    changed = await ledger.set_category(session, user.id, transaction_id, body.category, body.scope)
    await session.commit()
    return CategoryChanged.model_validate(changed)


@router.put("/transactions/{transaction_id}/split", tags=["transactions"])
async def split_purchase(
    transaction_id: uuid.UUID, body: SplitInput, user: CurrentUser, session: Session
) -> TransactionRead:
    """Divide a purchase over categories, and mark what a friend will pay back."""
    parts = [
        owed_part(part.amount_cents, part.owed_by)
        if part.owed_by
        else own_part(part.amount_cents, part.category or Category.UNCATEGORIZED)
        for part in body.parts
    ]
    item = await splits.split(session, user.id, transaction_id, parts)
    [read] = await _read_items(session, [item])
    await session.commit()
    return read


@router.delete("/transactions/{transaction_id}/split", tags=["transactions"])
async def put_together(
    transaction_id: uuid.UUID, user: CurrentUser, session: Session
) -> TransactionRead:
    item = await splits.put_together(session, user.id, transaction_id)
    [read] = await _read_items(session, [item])
    await session.commit()
    return read


@router.get("/owed", tags=["transactions"])
async def read_owed(user: CurrentUser, session: Session) -> OwedList:
    """What friends have yet to pay back."""
    owed = await splits.still_owed(session, user.id)
    return OwedList(
        total_cents=-sum(found.part.amount_cents for found in owed),
        items=[
            OwedRead(
                id=found.part.id,
                owed_by=found.part.owed_by or "",
                amount_cents=-found.part.amount_cents,
                description=found.bought.description,
                posted_on=found.bought.posted_on,
                deposit=DepositRead.model_validate(found.deposit) if found.deposit else None,
            )
            for found in owed
        ],
    )


@router.put("/owed/{part_id}", tags=["transactions"], status_code=204)
async def update_owed(
    part_id: uuid.UUID, body: PaidBack, user: CurrentUser, session: Session
) -> None:
    await splits.set_paid_back(
        session,
        user.id,
        part_id,
        today_for(user) if body.is_paid_back else None,
        body.deposit_id if body.is_paid_back else None,
    )
    await session.commit()


@router.post("/transactions/bulk", tags=["transactions"])
async def set_many(body: BulkUpdate, user: CurrentUser, session: Session) -> BulkUpdated:
    changed = await bulk.assign(
        session, user.id, body.category, body.rows(), remember_shops=body.remember_shops
    )
    await session.commit()
    return BulkUpdated.model_validate(changed)


@router.post("/transactions/verdict", tags=["transactions"])
async def set_verdict(body: VerdictUpdate, user: CurrentUser, session: Session) -> VerdictUpdated:
    """Say whether purchases were worth it, one or many at a time."""
    conditions = await bulk.picked_rows(session, user.id, body.rows())
    changed = await sides.set_verdict(session, user.id, conditions, body.verdict)
    await session.commit()
    return VerdictUpdated.model_validate(changed)


@router.post("/transactions/bulk/shops", tags=["transactions"])
async def answer_shops(body: ShopAnswers, user: CurrentUser, session: Session) -> BulkUpdated:
    """An answer for each of several shops, so our guesses can be accepted in one press."""
    answers: dict[str, list[uuid.UUID]] = defaultdict(list)
    for answer in body.answers:
        answers[answer.category].append(answer.transaction_id)
    changed = await bulk.answer_shops(session, user.id, answers)
    await session.commit()
    return BulkUpdated.model_validate(changed)


@router.post("/transactions/bulk/{change_id}/undo", tags=["transactions"])
async def undo_many(change_id: uuid.UUID, user: CurrentUser, session: Session) -> CategoryUpdated:
    updated = await bulk.undo(session, user.id, change_id)
    await session.commit()
    return CategoryUpdated(updated=updated)
