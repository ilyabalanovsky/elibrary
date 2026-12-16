import pytest

from app.schemas.books import BookCard
from app.services.recommendations import recommend


def make_book(number, description):
    return BookCard(
        id=number,
        title=f"Книга {number}",
        author=f"Автор {number}",
        category=f"Жанр {number}",
        year=2020,
        birth_year=None,
        description=description,
        owner_id=None,
        rating=None,
        reviews_count=0,
    )


def test_genre_description_and_author_weights():
    books = [make_book(i, "магия") for i in range(1, 6)]
    books[1].author = books[0].author
    books[1].description = "драконы"
    books[3].category = books[0].category.upper()
    books[3].description = "замок"
    books[4].category = books[0].category
    assert [b.id for b in recommend(books, {1})] == [5, 4, 3, 2]


def test_threshold_includes_exact_boundary():
    # Каждый термин встречается дважды, поэтому у них одинаковый вес TF-IDF.
    books = [
        make_book(1, "магия замок школа дракон"),
        make_book(2, "магия"),
        make_book(3, "замок война"),
        make_book(4, "школа дракон война"),
    ]
    assert [b.id for b in recommend(books, {1})] == [4, 2]


def test_only_stop_words_still_match_author():
    books = [make_book(i, "Это он и она") for i in range(1, 4)]
    books[1].author = books[0].author.upper()
    assert recommend(books, {1}) == [books[1]]


def test_rare_word_has_more_weight():
    books = [
        make_book(1, "история экспедиция"),
        make_book(2, "история"),
        make_book(3, "экспедиция"),
        make_book(4, "история"),
    ]
    assert [b.id for b in recommend(books, {1})] == [3, 2, 4]


def test_profile_uses_all_finished_books():
    books = [
        make_book(1, "космос"),
        make_book(2, "океан"),
        make_book(3, "космос океан"),
        make_book(4, "космос"),
        make_book(5, "океан"),
    ]
    result = recommend(books, {1, 2})
    assert result[0].id == 3
    assert {b.id for b in result} == {3, 4, 5}


def test_limit_and_equal_scores():
    books = [make_book(i, "океан") for i in range(14, 0, -1)]
    assert [b.id for b in recommend(books, {1})] == list(range(2, 12))


def test_unrelated_books_and_stop_words():
    books = [
        make_book(1, "Океан и шторм. Фрагмент."),
        make_book(2, "Космос и звёзды. Фрагмент."),
    ]
    assert recommend(books, {1}) == []


@pytest.mark.parametrize(
    "title, expected",
    [
        ("Четвёртое крыло", "Железное пламя"),
        ("Рассвет Жатвы", "Баллада о змеях и певчих птицах"),
        ("Атомные привычки", "Теория «Пусть они…»"),
        ("Парус", "Утёс"),
    ],
)
async def test_demo_books(client, auth, title, expected):
    from app.db.seed import seed

    await seed()
    data = (await client.get("/api/books", params={"title": title})).json()
    book_id = data["items"][0]["id"]
    await client.put(f"/api/shelf/finished/{book_id}", headers=auth)
    results = (await client.get("/api/recommendations", headers=auth)).json()
    assert results[0]["title"] == expected
    assert all(item["id"] != book_id for item in results)
