from datetime import date
from typing import Annotated

from fastapi import APIRouter, Query, Response
from fastapi.responses import StreamingResponse
from sqlalchemy import func, or_, select

from app.api.auth import Reader
from app.db.session import DB
from app.models import Author, Book, Category
from app.schemas.books import BookDetails, BookId, BookInput, Catalog, ExternalBook
from app.services import external
from app.services.catalog import card, cards_query, details, fill_book, get_book

router = APIRouter(tags=["Книги"])
Filter = Annotated[str, Query(max_length=200, pattern=r"\S")]


def contains(column, value):
    # autoescape делает % и _ обычными символами поисковой строки.
    return func.lower(column).contains(value.strip().lower(), autoescape=True)


@router.get(
    "/books", description="Найти книги по заданным фильтрам и вернуть одну страницу."
)
async def catalog(
    db: DB,
    q: Filter = "",
    title: Filter = "",
    author: Filter = "",
    category: Filter = "",
    year: int | None = Query(None, ge=1, le=date.today().year),
    page: int = Query(1, ge=1, le=1000000),
    size: int = Query(12, ge=1, le=100),
) -> Catalog:
    query = cards_query().join(Book.author).join(Book.category)
    if q:
        query = query.where(
            or_(
                contains(Book.title, q),
                contains(Author.name, q),
                contains(Category.name, q),
            )
        )
    if title:
        query = query.where(contains(Book.title, title))
    if author:
        query = query.where(contains(Author.name, author))
    if category:
        query = query.where(func.lower(Category.name) == category.strip().lower())
    if year:
        query = query.where(Book.year == year)
    total = await db.scalar(select(func.count()).select_from(query.subquery()))
    rows = await db.execute(
        query.order_by(Book.id.desc()).offset((page - 1) * size).limit(size)
    )
    return Catalog(items=[card(*row) for row in rows], total=total)


@router.get("/categories")
async def categories(db: DB) -> list[str]:
    return list(
        await db.scalars(
            select(Category.name).join(Book).distinct().order_by(Category.name)
        )
    )


@router.get("/external")
async def search_external(q: Filter) -> list[ExternalBook]:
    return await external.lookup(q.strip())


@router.get(
    "/events",
    response_class=StreamingResponse,
    description="Обновления каталога в формате Server-Sent Events.",
)
async def events():
    if external.cache is None:
        return Response(status_code=204)
    return StreamingResponse(
        external.book_events(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.get("/books/{book_id}")
async def read_book(book_id: BookId, db: DB) -> BookDetails:
    return await details(db, book_id)


@router.post("/books", status_code=201)
async def create_book(data: BookInput, db: DB, user: Reader) -> BookDetails:
    book = Book(owner_id=user.id)
    await fill_book(db, book, data)
    await db.commit()
    await external.publish("created", book.id)
    return await details(db, book.id)


@router.put("/books/{book_id}")
async def update_book(
    book_id: BookId, data: BookInput, db: DB, user: Reader
) -> BookDetails:
    book = await get_book(db, book_id, user.id)
    await fill_book(db, book, data)
    await db.commit()
    await external.publish("updated", book_id)
    return await details(db, book_id)


@router.delete("/books/{book_id}", status_code=204)
async def delete_book(book_id: BookId, db: DB, user: Reader):
    book = await get_book(db, book_id, user.id)
    await db.delete(book)
    await db.commit()
    await external.publish("deleted", book_id)
