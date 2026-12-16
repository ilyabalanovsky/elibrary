import json
import os
import socket
import subprocess
import sys
import time
from contextlib import contextmanager

import httpx


@contextmanager
def server(database, redis_url):
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    env = {**os.environ, "DATABASE_URL": database, "SEED": "0", "REDIS_URL": redis_url}
    process = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "app.main:app", "--port", str(port)],
        env=env,
    )
    try:
        with httpx.Client(
            base_url=f"http://127.0.0.1:{port}/api/", trust_env=False
        ) as api:
            for _ in range(150):
                if process.poll() is not None:
                    raise RuntimeError("Uvicorn завершился при запуске")
                try:
                    api.get("books", timeout=1).raise_for_status()
                    break
                except httpx.TransportError:
                    time.sleep(0.1)
            else:
                raise TimeoutError("Сервер не запустился")
            yield api
    finally:
        process.terminate()
        process.wait(timeout=10)


def check_event(lines, action, book_id):
    message = next(lines).removeprefix("data: ")
    assert json.loads(message) == {"action": action, "id": book_id}
    assert next(lines) == ""


def test_reader_journey(services):
    database = services["postgres"] + "/journey"
    redis_url = services["redis"]
    credentials = {"login": "reader", "password": "read-more"}
    with server(database, redis_url) as api:
        profile = {**credentials, "first_name": "Анна", "last_name": "Лис"}
        assert api.post("auth/register", json=profile).status_code == 201
        token = api.post("auth/login", json=credentials).json()["access_token"]
        api.headers["Authorization"] = "Bearer " + token
        book = dict(
            title="Сад",
            author="Анна Лис",
            category="Проза",
            year=2020,
            description="Короткий рассказ",
            content="В саду расцвела вишня.",
        )
        # Второй клиент получает изменения через настоящий Redis и HTTP-поток.
        with httpx.stream(
            "GET", api.base_url.join("events"), trust_env=False
        ) as stream:
            assert stream.status_code == 200
            lines = stream.iter_lines()
            assert next(lines) == "event: ready"
            assert next(lines) == "data: {}"
            assert next(lines) == ""
            created = api.post("books", json=book)
            assert created.status_code == 201
            book_id = created.json()["id"]
            check_event(lines, "created", book_id)
            book["description"] = "Обновлённое описание"
            assert api.put(f"books/{book_id}", json=book).status_code == 200
            check_event(lines, "updated", book_id)
        found = api.get("books", params={"q": "сад"}).json()["items"][0]
        book_id = found["id"]
        assert api.get(f"books/{book_id}").json()["content"] == book["content"]
        for section in ["favorite", "finished"]:
            assert api.put(f"shelf/{section}/{book_id}").status_code == 204
        review = api.put(
            f"books/{book_id}/reviews/me", json={"rating": 5, "text": "Уютно"}
        )
        assert review.status_code == 200
    with server(database, redis_url) as api:
        api.headers["Authorization"] = "Bearer " + token
        assert api.get("shelf/finished").json()[0]["rating"] == 5
        assert api.get("shelf/favorite").json()[0]["title"] == "Сад"
        with httpx.stream(
            "GET", api.base_url.join("events"), trust_env=False
        ) as stream:
            lines = stream.iter_lines()
            assert next(lines) == "event: ready"
            assert next(lines) == "data: {}"
            assert next(lines) == ""
            assert api.delete(f"books/{book_id}").status_code == 204
            check_event(lines, "deleted", book_id)
        assert api.get("shelf").json() == []
