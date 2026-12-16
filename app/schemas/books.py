from datetime import date
from typing import Annotated

from fastapi import Path
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

BookId = Annotated[int, Path(ge=1, le=2**31 - 1)]
Year = Annotated[int, Field(ge=1, le=date.today().year, strict=True)]
ShortText = Annotated[str, StringConstraints(min_length=1, max_length=200)]


class BookInput(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    title: ShortText
    author: ShortText
    birth_year: Year | None = None
    category: ShortText
    year: Year
    description: str = Field(min_length=1, max_length=4000)
    content: str = Field(default="", max_length=2_000_000)

    @model_validator(mode="after")
    def check_years(self):
        if self.birth_year and self.birth_year > self.year:
            raise ValueError("Книга издана раньше рождения автора")
        return self


class BookCard(BaseModel):
    id: int
    title: str
    author: str
    birth_year: int | None
    category: str
    year: int
    description: str
    owner_id: int | None
    rating: float | None
    reviews_count: int


class Catalog(BaseModel):
    items: list[BookCard]
    total: int


class BookDetails(BookCard):
    content: str


class ReviewInput(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    rating: int = Field(ge=1, le=5, strict=True)
    text: str = Field(default="", max_length=2000)


class ReviewOut(ReviewInput):
    user_id: int
    login: str


class ShelfItem(BaseModel):
    book_id: int
    favorite: bool
    finished: bool


class ExternalBook(BaseModel):
    title: str
    author: str
    year: int | None
    url: str
