import React from 'react'

const palettes = [
  ['#543e62', '#fff0d9'],
  ['#b8c2a3', '#253d34'],
  ['#b2ccda', '#183450'],
  ['#ded9cd', '#3c4753'],
  ['#782c35', '#f9e3be'],
  ['#d7b4bd', '#45283b'],
  ['#376163', '#f4e3ba'],
  ['#edc28e', '#593325'],
  ['#24516a', '#faf0d7'],
  ['#e3d9b8', '#273f46'],
  ['#193d36', '#f3dfb2'],
  ['#bb6048', '#fff8e9'],
  ['#343958', '#f6deb1'],
]

export default function Cover({ book }) {
  // псевдослучайный выбор по id сохраняет цвет книги при перезагрузке
  const index = Math.floor(((book.id * 0.618034) % 1) * palettes.length)
  const [background, color] = palettes[index]
  return (
    <div className="cover" style={{ background, color }} aria-hidden="true">
      <div className="print">
        <small>{book.author}</small>
        <strong style={{ fontSize: book.title.length > 20 ? '11cqw' : '14cqw' }}>{book.title}</strong>
      </div>
    </div>
  )
}
