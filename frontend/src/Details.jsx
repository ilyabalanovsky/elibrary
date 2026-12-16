import React, { useEffect, useState } from 'react'
import { BookOpen, Check, Star, Heart } from 'lucide-react'
import Cover from './Cover'
import { api } from './api'

export default function Details({ id, updated, user, flags, toggle, login, edit, done, reload, run }) {
  const [book, setBook] = useState(null)
  const [reviews, setReviews] = useState([])
  const [reading, setReading] = useState(false)
  const [rating, setRating] = useState(0)
  const [text, setText] = useState('')
  const path = '/books/' + id
  const mine = reviews.find((r) => r.user_id === user?.id)
  async function load() {
    const [item, list] = await Promise.all([api(path), api(path + '/reviews')])
    const review = list.find((r) => r.user_id === user?.id)
    setRating(review?.rating || 0)
    setText(review?.text || '')
    setReviews(list)
    setBook(item)
  }
  useEffect(() => {
    run(load)
  }, [id])
  // при обновлении книги сохраняем черновик отзыва
  useEffect(() => {
    if (updated) run(async () => setBook(await api(path)))
  }, [updated])
  function review(method) {
    run(async () => {
      await api(path + '/reviews/me', method, method === 'PUT' ? { rating, text } : undefined)
      await load()
      reload()
    })
  }
  if (!book) return <p>Загрузка…</p>
  if (reading)
    return (
      <div className="reader">
        <button className="link" onClick={() => setReading(false)}>
          ← К описанию
        </button>
        <h2>{book.title}</h2>
        <p>{book.content}</p>
        <button className="primary" onClick={() => toggle('finished', id)}>
          {flags.finished ? 'Снять отметку «Прочитано»' : 'Отметить прочитанной'}
        </button>
      </div>
    )
  return (
    <>
      <div className="summary">
        <Cover book={book} />
        <div>
          <small>
            {book.category} · {book.year}
          </small>
          <h2>{book.title}</h2>
          <p>{book.author}</p>
          <span className="rating">
            <Star size={16} fill="currentColor" />
            {book.rating ?? 'Нет оценок'} · Отзывы ({book.reviews_count})
          </span>
        </div>
      </div>
      <p>{book.description}</p>
      <div className="actions">
        {book.content ? (
          <button className="primary" onClick={() => setReading(true)}>
            <BookOpen /> Читать
          </button>
        ) : (
          <small>Текст не добавлен</small>
        )}
        <button className={flags.favorite ? 'selected' : 'muted'} onClick={() => toggle('favorite', id)}>
          <Heart fill={flags.favorite ? 'currentColor' : 'none'} />
          {flags.favorite ? 'В избранном' : 'В избранное'}
        </button>
        <button
          aria-pressed={!!flags.finished}
          className={flags.finished ? 'selected' : 'muted'}
          onClick={() => toggle('finished', id)}
        >
          <Check />
          Прочитано
        </button>
      </div>
      {user && user.id === book.owner_id && (
        <div className="actions">
          <button className="link" onClick={() => edit(book)}>
            Редактировать
          </button>
          <button
            className="link danger"
            onClick={() => {
              if (confirm('Удалить книгу и все отзывы?'))
                run(async () => {
                  await api(path, 'DELETE')
                  done()
                })
            }}
          >
            Удалить книгу
          </button>
        </div>
      )}
      <hr />
      <h3>Отзывы</h3>
      {user ? (
        <form
          onSubmit={(e) => {
            e.preventDefault()
            review('PUT')
          }}
        >
          <div className="stars">
            {[1, 2, 3, 4, 5].map((i) => (
              <button key={i} aria-label={'Оценка ' + i} type="button" onClick={() => setRating(i)}>
                <Star fill={rating >= i ? 'currentColor' : 'none'} />
              </button>
            ))}
          </div>
          <textarea
            placeholder="Ваш отзыв"
            aria-label="Ваш отзыв"
            value={text}
            onChange={(e) => setText(e.target.value)}
            maxLength={2000}
          />
          <div className="actions">
            <button className="primary" disabled={!rating}>
              {mine ? 'Изменить отзыв' : 'Оставить отзыв'}
            </button>
            {mine && (
              <button type="button" className="link danger" onClick={() => review('DELETE')}>
                Удалить отзыв
              </button>
            )}
          </div>
        </form>
      ) : (
        <button className="link" onClick={login}>
          Войдите, чтобы оставить отзыв
        </button>
      )}
      {reviews.map((r) => (
        <div key={r.user_id} className="review">
          <b>{r.login}</b> · ★ {r.rating}
          <p>{r.text}</p>
        </div>
      ))}
    </>
  )
}
