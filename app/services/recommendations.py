import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from app.schemas.books import BookCard

GENRE_WEIGHT = 0.5
DESCRIPTION_WEIGHT = 0.3
AUTHOR_WEIGHT = 0.2
MIN_SCORE = 0.15

# Служебные слова и пометка об отрывке не описывают тему книги.
STOP_WORDS = (
    "без бы был была были было для его её ее из или им их как на не но об от по "
    "при со то что это этой он она они за во до же где ему ей уже чтобы "
    "чем тем кто всех фрагмент"
).split()


def recommend(books: list[BookCard], finished: set[int]) -> list[BookCard]:
    read_indices = [i for i, book in enumerate(books) if book.id in finished]
    if not read_indices or len(read_indices) == len(books):
        return []

    genres = {books[i].category.casefold() for i in read_indices}
    authors = {books[i].author.casefold() for i in read_indices}
    descriptions = [book.description for book in books]
    vectorizer = TfidfVectorizer(stop_words=STOP_WORDS)
    analyze = vectorizer.build_analyzer()

    # Если в прочитанных описаниях нет значимых слов, остаются жанр и автор.
    similarities = np.zeros(len(books))
    if any(analyze(descriptions[i]) for i in read_indices):
        vectors = vectorizer.fit_transform(descriptions)
        profile = np.asarray(vectors[read_indices].mean(axis=0)).reshape(1, -1)
        similarities = cosine_similarity(profile, vectors)[0]

    matches = []
    for book, similarity in zip(books, similarities):
        if book.id in finished:
            continue
        score = DESCRIPTION_WEIGHT * similarity
        if book.category.casefold() in genres:
            score += GENRE_WEIGHT
        if book.author.casefold() in authors:
            score += AUTHOR_WEIGHT
        if score >= MIN_SCORE:
            matches.append((score, book))

    matches.sort(key=lambda pair: (-pair[0], pair[1].id))
    return [book for _, book in matches[:10]]
