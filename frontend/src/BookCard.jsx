import React from 'react'
import { Heart, Check, Star } from 'lucide-react'
import Cover from './Cover'

export default function BookCard({ book, flags, show, toggle }) {
  return (
    <article>
      <button className="open" onClick={() => show({ id: book.id })}>
        <Cover book={book} />
        <b>{book.title}</b>
        <span>{book.author}</span>
      </button>
      <div className="meta">
        {book.rating && (
          <span className="rating">
            <Star size={14} fill="currentColor" />
            {book.rating}
          </span>
        )}
        {book.category} · {book.year}
        {flags.finished && <Check size={16} aria-label="Прочитано" />}
      </div>
      <button
        className={'heart ' + (flags.favorite ? 'liked' : '')}
        aria-label={(flags.favorite ? 'Убрать из избранного: ' : 'В избранное: ') + book.title}
        onClick={() => toggle('favorite', book.id)}
      >
        <Heart fill={flags.favorite ? 'currentColor' : 'none'} />
      </button>
    </article>
  )
}
