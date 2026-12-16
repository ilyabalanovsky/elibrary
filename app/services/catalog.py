from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import undefer

from app.db.session import DB
from app.models import Author, Book, Category, Review
from app.schemas.books import BookCard, BookDetails, BookInput


def cards_query():
    # Внешнее соединение сохраняет в каталоге книги без оценок.
    ratings = (
        select(
            Review.book_id,
            func.avg(Review.rating).label("average"),
            func.count().label("amount"),
        )
        .group_by(Review.book_id)
        .subquery()
    )
    return select(
        Book, ratings.c.average, func.coalesce(ratings.c.amount, 0)
    ).outerjoin(ratings, ratings.c.book_id == Book.id)


def card(book: Book, rating: float | None, count: int) -> BookCard:
    return BookCard(
        id=book.id,
        title=book.title,
        year=book.year,
        description=book.description,
        author=book.author.name,
        birth_year=book.author.birth_year,
        category=book.category.name,
        owner_id=book.owner_id,
        rating=round(rating, 1) if rating else None,
        reviews_count=count,
    )


async def details(db: DB, book_id: int) -> BookDetails:
    query = cards_query().where(Book.id == book_id).options(undefer(Book.content))
    row = (await db.execute(query)).first()
    if not row:
        raise HTTPException(404, "Книга не найдена")
    return BookDetails(**card(*row).model_dump(), content=row[0].content)


async def get_book(db: DB, book_id: int, owner_id: int | None = None) -> Book:
    book = await db.get(Book, book_id)
    if not book:
        raise HTTPException(404, "Книга не найдена")
    if owner_id is not None and owner_id != book.owner_id:
        raise HTTPException(403, "Изменять можно только свои книги")
    return book


async def fill_book(db: DB, book: Book, data: BookInput):
    author = await db.scalar(
        select(Author).where(func.lower(Author.name) == data.author.lower())
    )
    if not author:
        author = Author(name=data.author, birth_year=data.birth_year)
    elif data.birth_year and author.birth_year is None:
        others = select(Book.year, Book.owner_id).where(
            Book.author_id == author.id, Book.id != book.id
        )
        for year, owner_id in await db.execute(others):
            if owner_id != book.owner_id:
                raise HTTPException(
                    403, "У автора есть чужие книги. Оставьте год рождения пустым"
                )
            if data.birth_year > year:
                raise HTTPException(422, "Год рождения позже первого издания")
        author.birth_year = data.birth_year
    elif data.birth_year and author.birth_year != data.birth_year:
        raise HTTPException(409, "У этого автора другой год рождения")
    if author.birth_year and author.birth_year > data.year:
        raise HTTPException(422, "Проверьте год издания")
    category = await db.scalar(
        select(Category).where(func.lower(Category.name) == data.category.lower())
    )
    book.category = category or Category(name=data.category)
    book.author = author
    book.title = data.title
    book.year = data.year
    book.content = data.content
    book.description = data.description
    db.add(book)
    await db.flush()
