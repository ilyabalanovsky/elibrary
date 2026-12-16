import asyncio
from typing import Literal

from fastapi import APIRouter, HTTPException
from sqlalchemy import select

from app.api.auth import Reader
from app.db.session import DB
from app.models import Book, Review, Shelf
from app.schemas.books import BookCard, BookId, ReviewInput, ReviewOut, ShelfItem
from app.services.catalog import card, cards_query, get_book
from app.services.recommendations import recommend

router = APIRouter(tags=["Личная библиотека и отзывы"])
Section = Literal["favorite", "finished"]


@router.get("/shelf", response_model=list[ShelfItem])
async def shelf(db: DB, user: Reader):
    return (await db.scalars(select(Shelf).where(Shelf.user_id == user.id))).all()


@router.get("/shelf/{section}")
async def section_books(section: Section, db: DB, user: Reader) -> list[BookCard]:
    flag = Shelf.favorite if section == "favorite" else Shelf.finished
    rows = await db.execute(
        cards_query()
        .join(Shelf)
        .where(Shelf.user_id == user.id, flag.is_(True))
        .order_by(Book.id.desc())
    )
    return [card(*row) for row in rows]


@router.put("/shelf/{section}/{book_id}", status_code=204)
async def add_to_shelf(section: Section, book_id: BookId, db: DB, user: Reader):
    await get_book(db, book_id)
    item = await db.get(Shelf, (user.id, book_id)) or Shelf(
        user_id=user.id, book_id=book_id
    )
    if section == "favorite":
        item.favorite = True
    else:
        item.finished = True
    db.add(item)
    await db.commit()


@router.delete("/shelf/{section}/{book_id}", status_code=204)
async def remove_from_shelf(section: Section, book_id: BookId, db: DB, user: Reader):
    item = await db.get(Shelf, (user.id, book_id))
    if not item or not (item.favorite if section == "favorite" else item.finished):
        raise HTTPException(404, "Книга отсутствует в разделе")
    if section == "favorite":
        item.favorite = False
    else:
        item.finished = False
    if not item.favorite and not item.finished:
        await db.delete(item)
    await db.commit()


@router.get(
    "/recommendations",
    description="Подобрать до десяти непрочитанных книг по истории чтения.",
)
async def recommendations(db: DB, user: Reader) -> list[BookCard]:
    history = select(Shelf.book_id).where(
        Shelf.user_id == user.id, Shelf.finished.is_(True)
    )
    finished = set(await db.scalars(history))
    if not finished:
        return []

    books = [card(*row) for row in await db.execute(cards_query())]
    # Расчёт TF-IDF не должен задерживать обработку других запросов.
    return await asyncio.to_thread(recommend, books, finished)


@router.get("/books/{book_id}/reviews", response_model=list[ReviewOut])
async def reviews(book_id: BookId, db: DB):
    await get_book(db, book_id)
    return (
        await db.scalars(
            select(Review).where(Review.book_id == book_id).order_by(Review.user_id)
        )
    ).all()


@router.put("/books/{book_id}/reviews/me", response_model=ReviewOut)
async def save_review(book_id: BookId, data: ReviewInput, db: DB, user: Reader):
    await get_book(db, book_id)
    review = await db.get(Review, (user.id, book_id))
    if not review:
        review = Review(book_id=book_id, user=user)
        db.add(review)
    review.rating = data.rating
    review.text = data.text
    await db.commit()
    return review


@router.delete("/books/{book_id}/reviews/me", status_code=204)
async def remove_review(book_id: BookId, db: DB, user: Reader):
    review = await db.get(Review, (user.id, book_id))
    if not review:
        raise HTTPException(404, "Отзыв не найден")
    await db.delete(review)
    await db.commit()
