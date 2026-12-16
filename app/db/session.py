import os
from typing import Annotated

from fastapi import Depends, HTTPException
from sqlalchemy.exc import DataError, IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

DATABASE_URL = os.environ["DATABASE_URL"]
engine = create_async_engine(DATABASE_URL, pool_pre_ping=True)
Session = async_sessionmaker(engine, expire_on_commit=False)


async def get_session():
    async with Session() as session:
        try:
            yield session
        except DataError as error:
            await session.rollback()
            raise HTTPException(422, "Недопустимое значение поля") from error
        except IntegrityError as error:
            await session.rollback()
            raise HTTPException(409, "Конфликт данных при сохранении") from error


DB = Annotated[AsyncSession, Depends(get_session)]
