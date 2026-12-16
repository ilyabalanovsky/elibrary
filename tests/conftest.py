import httpx
import pytest
from sqlalchemy import text


@pytest.fixture
async def client(monkeypatch, services):
    # Настройки задаём до первого импорта приложения, в отдельной временной БД.
    url = services["postgres"] + "/postgres"
    monkeypatch.setenv("DATABASE_URL", url)
    monkeypatch.setenv("SEED", "0")
    monkeypatch.delenv("REDIS_URL", raising=False)
    from app.db.session import engine
    from app.main import app

    assert engine.url.render_as_string(hide_password=False) == url
    async with app.router.lifespan_context(app):
        async with engine.begin() as conn:
            await conn.execute(
                text("TRUNCATE users, authors, categories RESTART IDENTITY CASCADE")
            )
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as api:
            yield api


@pytest.fixture
def book():
    return dict(
        title="Парус",
        author="Михаил Лермонтов",
        birth_year=1814,
        category="Поэзия",
        year=1841,
        description="О море",
        content="Текст",
    )


@pytest.fixture
async def reader(client):
    async def create(login="anna"):
        credentials = dict(login=login, password="Password1")
        result = await client.post(
            "/api/auth/register",
            json={**credentials, "first_name": "Анна", "last_name": "Иванова"},
        )
        assert result.status_code == 201
        tokens = (await client.post("/api/auth/login", json=credentials)).json()
        return {"Authorization": "Bearer " + tokens["access_token"]}

    return create


@pytest.fixture
async def auth(reader):
    return await reader()


@pytest.fixture
async def saved(client, auth, book):
    result = await client.post("/api/books", json=book, headers=auth)
    assert result.status_code == 201, result.text
    return result.json()["id"]
