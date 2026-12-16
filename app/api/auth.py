import asyncio
import time
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import delete, select

from app.core.security import digest, issue_tokens, matches, password_hash
from app.db.session import DB
from app.models import Token, User
from app.schemas.auth import (
    Credentials,
    PasswordChange,
    Profile,
    Refresh,
    Registration,
    Tokens,
)

router = APIRouter(prefix="/auth", tags=["Аккаунт"])
Bearer = Annotated[HTTPAuthorizationCredentials, Depends(HTTPBearer())]


async def current_user(db: DB, bearer: Bearer) -> User:
    user = await db.scalar(
        select(User)
        .join(Token)
        .where(
            Token.digest == digest(bearer.credentials),
            Token.refresh.is_(False),
            Token.expires > int(time.time()),
        )
    )
    if not user:
        raise HTTPException(401, "Войдите заново")
    return user


Reader = Annotated[User, Depends(current_user)]


@router.post(
    "/register",
    status_code=201,
    response_model=Profile,
    description="Создать аккаунт и вернуть открытые поля профиля.",
)
async def register(data: Registration, db: DB):
    # Вычисление хеша не должно задерживать другие корутины.
    hashed = await asyncio.to_thread(password_hash, data.password)
    user = User(**data.model_dump(exclude={"password"}), password_hash=hashed)
    db.add(user)
    await db.commit()
    return user


@router.post("/login", description="Проверить пароль и выдать пару токенов.")
async def login(data: Credentials, db: DB) -> Tokens:
    user = await db.scalar(select(User).where(User.login == data.login))
    if not user or not await asyncio.to_thread(
        matches, data.password, user.password_hash
    ):
        raise HTTPException(401, "Неверный логин или пароль")
    return await issue_tokens(db, user.id)


@router.post(
    "/refresh", description="Обменять действующий токен обновления на новую пару."
)
async def refresh(data: Refresh, db: DB) -> Tokens:
    # DELETE RETURNING не позволит обменять один refresh-токен дважды.
    user_id = await db.scalar(
        delete(Token)
        .where(
            Token.digest == digest(data.refresh_token),
            Token.refresh.is_(True),
            Token.expires > int(time.time()),
        )
        .returning(Token.user_id)
    )
    if not user_id:
        raise HTTPException(401, "Обновление сессии невозможно")
    return await issue_tokens(db, user_id)


@router.get("/me", response_model=Profile)
async def me(user: Reader):
    return user


@router.put(
    "/password",
    status_code=204,
    description="Заменить пароль и завершить все сессии пользователя.",
)
async def change_password(data: PasswordChange, user: Reader, db: DB):
    if not await asyncio.to_thread(matches, data.old_password, user.password_hash):
        raise HTTPException(403, "Текущий пароль неверен")
    if data.new_password == data.old_password:
        raise HTTPException(422, "Новый пароль должен отличаться")
    user.password_hash = await asyncio.to_thread(password_hash, data.new_password)
    await db.execute(delete(Token).where(Token.user_id == user.id))
    await db.commit()
