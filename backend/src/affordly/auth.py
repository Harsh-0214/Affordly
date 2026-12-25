"""Sign-in, built on fastapi-users. Sessions live in the database so they can be revoked."""

import hashlib
import uuid
from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import Depends
from fastapi_users import BaseUserManager, FastAPIUsers, InvalidPasswordException, UUIDIDMixin
from fastapi_users import schemas as user_schemas
from fastapi_users.authentication import AuthenticationBackend, CookieTransport
from fastapi_users.authentication.strategy.db import DatabaseStrategy
from fastapi_users_db_sqlalchemy import SQLAlchemyUserDatabase
from fastapi_users_db_sqlalchemy.access_token import SQLAlchemyAccessTokenDatabase
from sqlalchemy.ext.asyncio import AsyncSession

from affordly.config import Settings, get_settings
from affordly.db import get_session
from affordly.models import AccessToken, User

MIN_PASSWORD_LENGTH = 10
MAX_PASSWORD_LENGTH = 128

type UserDatabase = SQLAlchemyUserDatabase[User, uuid.UUID]
type TokenDatabase = SQLAlchemyAccessTokenDatabase[AccessToken]


class UserRead(user_schemas.BaseUser[uuid.UUID]):
    pass


class UserCreate(user_schemas.BaseUserCreate):
    pass


class UserManager(UUIDIDMixin, BaseUserManager[User, uuid.UUID]):
    async def validate_password(
        self, password: str, user: user_schemas.BaseUserCreate | User
    ) -> None:
        if len(password) < MIN_PASSWORD_LENGTH:
            raise InvalidPasswordException(f"Use at least {MIN_PASSWORD_LENGTH} characters.")
        if len(password) > MAX_PASSWORD_LENGTH:
            raise InvalidPasswordException(f"Use at most {MAX_PASSWORD_LENGTH} characters.")
        if user.email.lower() in password.lower():
            raise InvalidPasswordException("Your password should not contain your email.")


def digest(token: str) -> str:
    # Tokens are 256 bits of randomness, so they need no salt or slow hash.
    return hashlib.sha256(token.encode()).hexdigest()


class HashedTokenStrategy(DatabaseStrategy[User, uuid.UUID, AccessToken]):
    """Stores only a digest, so a leaked database does not contain usable sessions."""

    async def read_token(
        self, token: str | None, user_manager: BaseUserManager[User, uuid.UUID]
    ) -> User | None:
        return await super().read_token(digest(token) if token else None, user_manager)

    async def write_token(self, user: User) -> str:
        fields = self._create_access_token_dict(user)
        token = str(fields["token"])
        await self.database.create({**fields, "token": digest(token)})
        return token

    async def destroy_token(self, token: str, user: User) -> None:
        await super().destroy_token(digest(token), user)


def get_user_database(session: Annotated[AsyncSession, Depends(get_session)]) -> UserDatabase:
    return SQLAlchemyUserDatabase(session, User)


async def get_user_manager(
    database: Annotated[UserDatabase, Depends(get_user_database)],
) -> AsyncIterator[UserManager]:
    yield UserManager(database)


def get_strategy(
    session: Annotated[AsyncSession, Depends(get_session)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> HashedTokenStrategy:
    tokens: TokenDatabase = SQLAlchemyAccessTokenDatabase(session, AccessToken)
    return HashedTokenStrategy(tokens, lifetime_seconds=settings.session_days * 86_400)


def _cookie_transport(settings: Settings) -> CookieTransport:
    # The __Host- prefix makes browsers refuse the cookie unless it is Secure and host-only.
    return CookieTransport(
        cookie_name="__Host-affordly" if settings.cookie_secure else "affordly_session",
        cookie_max_age=settings.session_days * 86_400,
        cookie_secure=settings.cookie_secure,
        cookie_httponly=True,
        cookie_samesite="lax",
    )


backend = AuthenticationBackend(
    name="session", transport=_cookie_transport(get_settings()), get_strategy=get_strategy
)
users = FastAPIUsers[User, uuid.UUID](get_user_manager, [backend])

CurrentUser = Annotated[User, Depends(users.current_user(active=True))]
Session = Annotated[AsyncSession, Depends(get_session)]
Manager = Annotated[UserManager, Depends(get_user_manager)]
Strategy = Annotated[HashedTokenStrategy, Depends(get_strategy)]
