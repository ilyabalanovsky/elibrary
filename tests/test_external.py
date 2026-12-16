from unittest.mock import AsyncMock, MagicMock

import httpx
import pytest
from redis.exceptions import RedisError


async def test_external_search(client, monkeypatch):
    from app.services import external

    cache = AsyncMock()
    cache.get.return_value = None
    monkeypatch.setattr(external, "cache", cache)
    doc = {"title": "Гамлет", "author_name": ["Шекспир"], "key": "/works/OL123W"}
    response = httpx.Response(
        200,
        request=httpx.Request("GET", "https://openlibrary.org"),
        json={"docs": [{}, doc]},
    )
    get = AsyncMock(return_value=response)
    # Подменяем только запрос к внешнему серверу, не сам тестовый клиент.
    request = client.get
    monkeypatch.setattr(httpx.AsyncClient, "get", get)
    path = "/api/external?q=Hamlet"
    result = await request(path)
    assert result.status_code == 200
    assert result.json() == [
        {
            "title": "Гамлет",
            "author": "Шекспир",
            "year": None,
            "url": "https://openlibrary.org/works/OL123W",
        }
    ]
    cache.get.return_value = cache.set.call_args.args[1]
    assert (await request(path)).json() == result.json()
    get.assert_awaited_once()
    cache.get.return_value = None
    cache.set.return_value = False
    assert (await request(path)).status_code == 429
    cache.get.side_effect = RedisError()
    cache.set.side_effect = RedisError()
    assert (await request(path)).status_code == 200


@pytest.mark.parametrize("failure", [httpx.ConnectTimeout("timeout"), ValueError()])
async def test_unavailable(client, monkeypatch, failure):
    request = client.get
    monkeypatch.setattr(httpx.AsyncClient, "get", AsyncMock(side_effect=failure))
    assert (await request("/api/external?q=test")).status_code == 502
    assert (await request("/api/external?q=%20")).status_code == 422


async def test_notifications(client, monkeypatch, auth, book):
    from app.services import external

    cache = AsyncMock()
    monkeypatch.setattr(external, "cache", cache)
    result = await client.post("/api/books", json=book, headers=auth)
    assert result.status_code == 201
    cache.publish.assert_awaited_once_with("books", '{"action": "created", "id": 1}')
    cache.publish.side_effect = RedisError()
    assert (await client.delete("/api/books/1", headers=auth)).status_code == 204


async def test_invalid_external_response(client, monkeypatch):
    request = client.get
    response = httpx.Response(
        200,
        request=httpx.Request("GET", "https://openlibrary.org"),
        json={"docs": None},
    )
    monkeypatch.setattr(httpx.AsyncClient, "get", AsyncMock(return_value=response))
    assert (await request("/api/external?q=test")).status_code == 502


async def test_events_without_redis(client):
    assert (await client.get("/api/events")).status_code == 204


async def test_stream_disconnect(client, monkeypatch):
    from app.services import external

    cache = MagicMock()
    subscriber = cache.pubsub.return_value.__aenter__.return_value
    subscriber.get_message.side_effect = [
        {"type": "subscribe"},
        None,
        {"type": "message", "data": b'{"action":"created","id":7}'},
        RedisError("disconnect"),
    ]
    monkeypatch.setattr(external, "cache", cache)
    result = await client.get("/api/events")
    subscriber.subscribe.assert_awaited_once_with("books")
    assert result.headers["content-type"].startswith("text/event-stream")
    assert "event: ready" in result.text
    assert ": keep-alive" in result.text
    assert 'data: {"action":"created","id":7}' in result.text
    cache.pubsub.return_value.__aexit__.assert_awaited_once()
