import React, { useEffect, useState } from 'react'
import { Plus, Search, ChevronLeft, ChevronRight, SlidersHorizontal } from 'lucide-react'
import { api } from './api'
import BookCard from './BookCard'

function listPath(tab, filters) {
  if (tab === 'recommendations') return '/recommendations'
  if (tab !== 'catalog') return '/shelf/' + tab
  const params = new URLSearchParams({ size: 10 })
  for (const [key, value] of Object.entries(filters)) {
    if (String(value).trim()) params.set(key, String(value).trim())
  }
  return '/books?' + params
}

export default function Catalog({
  tab,
  title,
  filters,
  setFilters,
  shelf,
  show,
  toggle,
  navigate,
  version,
  alert,
  setError,
}) {
  const catalog = tab === 'catalog'
  const [categories, setCategories] = useState([])
  const [books, setBooks] = useState([])
  const [total, setTotal] = useState(0)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    api('/categories')
      .then(setCategories)
      .catch((e) => setError(e.message))
  }, [version])

  useEffect(() => {
    // небольшая задержка при наборе и защита от устаревших ответов
    let active = true
    const timer = setTimeout(
      async () => {
        setLoading(true)
        const path = listPath(tab, filters)
        try {
          const result = await api(path)
          if (!active) return
          // после удаления последней книги возвращаемся на доступную страницу
          if (catalog && filters.page > 1 && !result.items.length) {
            filter('page', Math.max(1, Math.ceil(result.total / 10)))
            return
          }
          setBooks(catalog ? result.items : result)
          setTotal(catalog ? result.total : result.length)
        } catch (e) {
          if (active) setError(e.message)
        } finally {
          if (active) setLoading(false)
        }
      },
      filters.q || filters.year ? 250 : 0,
    )
    return () => {
      active = false
      clearTimeout(timer)
    }
  }, [tab, filters, version])
  function filter(key, value) {
    setError('')
    setFilters({ ...filters, page: 1, [key]: value })
  }
  return (
    <main className="wrap">
      <div className="heading">
        <h1>
          {catalog ? 'Каталог книг' : title} <sup>{total}</sup>
        </h1>
        {catalog && (
          <button className="primary" onClick={() => show('editor')}>
            <Plus />
            Добавить книгу
          </button>
        )}
      </div>
      {catalog && (
        <div className="filters">
          <div className="search">
            <Search />
            <input
              type="search"
              aria-label="Поиск"
              maxLength={200}
              placeholder="Название, автор или категория"
              value={filters.q}
              onChange={(e) => filter('q', e.target.value)}
            />
          </div>
          <div className="select">
            <SlidersHorizontal />
            <select
              aria-label="Категория"
              value={filters.category}
              onChange={(e) => filter('category', e.target.value)}
            >
              <option value="">Все категории</option>
              {filters.category && !categories.includes(filters.category) && (
                <option>{filters.category}</option>
              )}
              {categories.map((c) => (
                <option key={c}>{c}</option>
              ))}
            </select>
          </div>
          <input
            aria-label="Год издания"
            placeholder="Год издания"
            inputMode="numeric"
            maxLength={4}
            value={filters.year}
            onChange={(e) => filter('year', e.target.value.replace(/\D/g, ''))}
          />
        </div>
      )}
      <datalist id="categories">
        {categories.map((c) => (
          <option key={c}>{c}</option>
        ))}
      </datalist>
      {alert}
      <section className="grid" aria-busy={loading}>
        {books.map((book) => (
          <BookCard key={book.id} book={book} flags={shelf[book.id] || {}} show={show} toggle={toggle} />
        ))}
      </section>
      {!loading && !books.length && (
        <div className="empty">
          <p>
            {catalog
              ? 'Книги не найдены'
              : tab === 'recommendations'
                ? 'Отметьте прочитанные книги. Здесь появятся похожие по автору, жанру или описанию.'
                : 'В этом разделе пока нет книг'}
          </p>
          <button className="link" onClick={() => navigate('catalog')}>
            {catalog ? 'Сбросить фильтры' : 'Перейти в каталог'}
          </button>
        </div>
      )}
      {catalog && total > 10 && (
        <div className="pages">
          <button
            disabled={filters.page === 1}
            aria-label="Назад"
            onClick={() => filter('page', filters.page - 1)}
          >
            <ChevronLeft />
          </button>
          {filters.page} / {Math.ceil(total / 10)}
          <button
            disabled={filters.page * 10 >= total}
            aria-label="Далее"
            onClick={() => filter('page', filters.page + 1)}
          >
            <ChevronRight />
          </button>
        </div>
      )}
    </main>
  )
}
