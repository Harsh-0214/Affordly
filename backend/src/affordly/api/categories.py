from typing import Annotated

from fastapi import APIRouter, Path
from pydantic import BaseModel, ConfigDict

from affordly.api.fields import ShortName
from affordly.auth import CurrentUser, Session
from affordly.domain.categories import OWN_KEY_PATTERN
from affordly.services.categories import list_own, remove_category, save_category

router = APIRouter(prefix="/categories", tags=["categories"])

type OwnKey = Annotated[str, Path(pattern=OWN_KEY_PATTERN)]


class OwnCategoryInput(BaseModel):
    name: ShortName
    is_need: bool


class OwnCategoryRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    key: str
    name: str
    is_need: bool


class OwnCategoryList(BaseModel):
    """Only the ones this person made. Everybody has the built-in ones."""

    own: list[OwnCategoryRead]


@router.get("")
async def read_categories(user: CurrentUser, session: Session) -> OwnCategoryList:
    own = await list_own(session, user.id)
    return OwnCategoryList(own=[OwnCategoryRead.model_validate(category) for category in own])


@router.post("")
async def create_category(
    body: OwnCategoryInput, user: CurrentUser, session: Session
) -> OwnCategoryRead:
    saved = await save_category(session, user.id, body.name, body.is_need)
    await session.commit()
    return OwnCategoryRead.model_validate(saved)


@router.put("/{key}")
async def update_category(
    key: OwnKey, body: OwnCategoryInput, user: CurrentUser, session: Session
) -> OwnCategoryRead:
    saved = await save_category(session, user.id, body.name, body.is_need, key)
    await session.commit()
    return OwnCategoryRead.model_validate(saved)


@router.delete("/{key}", status_code=204)
async def delete_category(key: OwnKey, user: CurrentUser, session: Session) -> None:
    await remove_category(session, user.id, key)
    await session.commit()
