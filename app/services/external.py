import json
import logging
import os
import re

import httpx
from fastapi import HTTPException
from redis.asyncio import Redis
from redis.exceptions import RedisError

from app.schemas.books import ExternalBook

url = os.getenv("REDIS_URL")
cache = Redis.from_url(url, socket_timeout=2, socket_connect_timeout=2) if url else None
logger = logging.getLogger(__name__)


async def publish(action: str, book_id: int):
    if cache:
        try:
            await cache.publish("books", json.dumps({"action": action, "id": book_id}))
        except RedisError:
            # Сбой уведомления не отменяет сохранённые в PostgreSQL изменения.
            logger.warning("Redis недоступен, событие пропущено")


async def book_events():
    # При закрытии вкладки контекстный менеджер освобождает подписку.
    try:
        async with cache.pubsub() as subscriber:
            await subscriber.subscribe("books")
            while True:
                message = await subscriber.get_message(timeout=15)
                if message is None:
                    yield ": keep-alive\n\n"
                elif message["type"] == "subscribe":
                    # После переподключения клиент обновит пропущенные изменения.
                    yield "event: ready\ndata: {}\n\n"
                elif message["type"] == "message":
                    yield f"data: {message['data'].decode()}\n\n"
    except RedisError:
        # EventSource сам подключится повторно после завершения потока.
        logger.warning("Подписка на каталог прервана")


async def lookup(query: str) -> list[ExternalBook]:
    key = "search:" + query.casefold()
    if cache:
        try:
            saved = await cache.get(key)
            if saved:
                return [ExternalBook(**item) for item in json.loads(saved)]
            if not await cache.set("openlibrary:timer", "1", nx=True, ex=1):
                raise HTTPException(429, "Повторите поиск через секунду")
        except RedisError:
            logger.warning("Кеш недоступен")

    params = {
        "q": query,
        "fields": "title,author_name,first_publish_year,key",
        "limit": 6,
    }
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            response = await client.get(
                "https://openlibrary.org/search.json",
                params=params,
                headers={"User-Agent": "ElibraryStudent/1.0"},
            )
            response.raise_for_status()
            docs = response.json()["docs"]
            if not isinstance(docs, list):
                raise ValueError
            result = [
                ExternalBook(
                    title=item["title"],
                    author=item["author_name"][0],
                    year=item.get("first_publish_year"),
                    url="https://openlibrary.org" + item["key"],
                )
                for item in docs
                if item.get("title")
                and item.get("author_name")
                and re.fullmatch(r"/works/OL\d+W", item.get("key", ""))
            ]
    except (httpx.HTTPError, ValueError, TypeError, KeyError, AttributeError) as error:
        raise HTTPException(502, "Open Library временно недоступна") from error

    if cache:
        try:
            await cache.set(key, json.dumps([b.model_dump() for b in result]), ex=600)
        except RedisError:
            logger.warning("Не удалось сохранить результат поиска")
    return result
