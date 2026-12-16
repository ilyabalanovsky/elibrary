from datetime import date

import pytest

BOOKS = "/api/books"


async def test_book_lifecycle(client, saved, book, auth, reader):
    path = f"{BOOKS}/{saved}"
    detail = (await client.get(path)).json()
    assert all(detail[k] == v for k, v in book.items())
    assert detail["rating"] is None
    assert (await client.post(BOOKS, json=book, headers=auth)).status_code == 409
    other = await reader("boris")
    assert (await client.put(path, headers=other, json=book)).status_code == 403
    assert (await client.delete(path, headers=other)).status_code == 403
    edited = {**book, "title": "Утёс", "content": "Другой текст", "year": 1843}
    response = await client.put(path, headers=auth, json=edited)
    assert response.status_code == 200
    assert (await client.get(path)).json()["content"] == edited["content"]
    assert (await client.delete(path, headers=auth)).status_code == 204
    assert (await client.get(path)).status_code == 404
    assert (await client.delete(path, headers=auth)).status_code == 404
    assert (await client.get(BOOKS)).json()["total"] == 0


async def test_search(client, auth, saved, book):
    second = {
        **book,
        "title": "Знак 100%",
        "author": "Пушкин",
        "birth_year": 1799,
        "category": "Роман",
        "year": 1833,
    }
    assert (await client.post(BOOKS, headers=auth, json=second)).status_code == 201
    assert set((await client.get("/api/categories")).json()) == {"Поэзия", "Роман"}
    for query in [
        {"title": "ПАР"},
        {"author": "лерМОН"},
        {"q": "поэзия"},
        {"category": "поэзия", "year": 1841},
        {"page": 2, "size": 1},
    ]:
        page = (await client.get(BOOKS, params=query)).json()
        assert [x["id"] for x in page["items"]] == [saved]
        assert "content" not in page["items"][0]
        assert page["total"] == (2 if "page" in query else 1)
    for query in [
        {"q": "' OR 1=1 --"},
        {"category": "роман", "year": 1841},
        {"page": 3},
    ]:
        assert (await client.get(BOOKS, params=query)).json()["items"] == []
    assert (await client.get(BOOKS, params={"q": "%"})).json()["total"] == 1


@pytest.mark.parametrize(
    "query",
    [
        {"page": 0},
        {"size": 101},
        {"size": 0},
        {"year": 0},
        {"year": date.today().year + 1},
        {"q": " "},
        {"q": "x" * 201},
        {"year": "abc"},
    ],
)
async def test_bad_filter(client, query):
    assert (await client.get(BOOKS, params=query)).status_code == 422


async def test_book_validation(client, auth, book, saved):
    for changes in [
        {"title": " "},
        {"category": ""},
        {"year": True},
        {"author": ""},
        {"year": 1813},
        {"year": date.today().year + 1},
        {"owner_id": 5},
        {"description": "x" * 4001},
        {"content": 123},
    ]:
        result = await client.post(BOOKS, headers=auth, json={**book, **changes})
        assert result.status_code == 422
    for changes, code in [
        ({"birth_year": 1810}, 409),
        ({"birth_year": None, "year": 1801}, 422),
    ]:
        result = await client.post(BOOKS, headers=auth, json={**book, **changes})
        assert result.status_code == code


async def test_anonymous(client, book):
    assert (await client.post(BOOKS, json=book)).status_code == 401
    for url in ["/api/shelf", "/api/recommendations", "/api/auth/me"]:
        assert (await client.get(url)).status_code == 401


async def test_seed_and_restart(client):
    from app.db.seed import BOOKS as DEMO
    from app.db.seed import seed

    await seed()
    await seed()
    result = (await client.get(BOOKS)).json()
    assert result["total"] == len(DEMO)
    assert result["items"][0]["owner_id"] is None


@pytest.mark.parametrize("value", ["-1", "0", "xyz", str(2**63)])
async def test_bad_id(client, value):
    assert (await client.get(f"/api/books/{value}")).status_code == 422


async def test_unknown_birth_year(client, auth, book):
    result = await client.post(BOOKS, headers=auth, json={**book, "birth_year": None})
    path = f"{BOOKS}/{result.json()['id']}"
    wrong = {**book, "birth_year": 1900, "year": 1910, "title": "Позднее издание"}
    assert (await client.post(BOOKS, headers=auth, json=wrong)).status_code == 422
    updated = await client.put(path, headers=auth, json=book)
    assert updated.json()["birth_year"] == book["birth_year"]


async def test_malformed_input(client):
    result = await client.post(
        "/api/auth/login",
        content=b"{bad json",
        headers={"Content-Type": "application/json"},
    )
    assert result.status_code == 422


async def test_postgres_text_validation(client):
    response = await client.get(BOOKS, params={"q": "a\x00b"})
    assert response.status_code == 422
    assert (await client.get(BOOKS)).status_code == 200


async def test_correct_both_years(client, auth, book):
    result = await client.post(BOOKS, headers=auth, json={**book, "birth_year": None})
    path = f"{BOOKS}/{result.json()['id']}"
    updated = await client.put(
        path, headers=auth, json={**book, "year": 1901, "birth_year": 1900}
    )
    assert updated.status_code == 200
    assert updated.json()["year"] == 1901
    assert updated.json()["birth_year"] == 1900


async def test_shared_author(client, auth, reader, book):
    original = await client.post(BOOKS, headers=auth, json={**book, "birth_year": None})
    other = await reader("second")
    second = {**book, "title": "Другая книга"}
    denied = await client.post(BOOKS, headers=other, json=second)
    assert denied.status_code == 403
    added = await client.post(BOOKS, headers=other, json={**second, "birth_year": None})
    assert added.status_code == 201
    path = f"{BOOKS}/{original.json()['id']}"
    assert (await client.put(path, headers=auth, json=book)).status_code == 403
    assert (await client.get(path)).json()["birth_year"] is None


async def test_birth_year_for_own_books(client, auth, book):
    first = await client.post(BOOKS, headers=auth, json={**book, "birth_year": None})
    second = await client.post(BOOKS, headers=auth, json={**book, "title": "Утёс"})
    assert second.status_code == 201
    original = await client.get(f"{BOOKS}/{first.json()['id']}")
    assert original.json()["birth_year"] == book["birth_year"]


async def test_seed_preserves_user_book(client, saved, auth):
    from app.db.seed import BOOKS, seed

    await client.put(f"/api/shelf/favorite/{saved}", headers=auth)
    await seed()
    await seed()
    assert (await client.get("/api/books")).json()["total"] == len(BOOKS)
    original = (await client.get(f"/api/books/{saved}")).json()
    assert original["owner_id"] is not None
    assert original["content"] == "Текст"
    assert (await client.get("/api/shelf/favorite", headers=auth)).json()[0][
        "id"
    ] == saved
