import React, { useState } from 'react'
import { Search, ExternalLink } from 'lucide-react'
import { api, saveTokens } from './api'

export function Account({ user, onLogin, logout, run }) {
  const [signup, setSignup] = useState(false)
  const [change, setChange] = useState(false)
  async function submit(data) {
    if (user) {
      await api('/auth/password', 'PUT', data)
      logout()
      return
    }
    if (signup) await api('/auth/register', 'POST', data)
    const { login, password } = data
    saveTokens(await api('/auth/login', 'POST', { login, password }))
    onLogin(await api('/auth/me'))
  }
  return (
    <form
      onSubmit={(e) => {
        e.preventDefault()
        const data = Object.fromEntries(new FormData(e.target))
        run(() => submit(data))
      }}
    >
      {user ? (
        <>
          <h2>Личный кабинет</h2>
          <p>
            {user.first_name} {user.last_name} · @{user.login}
          </p>
          <button type="button" className="link" onClick={() => setChange(!change)}>
            Сменить пароль
          </button>
          {change && (
            <>
              <label>
                Текущий пароль
                <input required type="password" name="old_password" minLength={8} />
              </label>
              <label>
                Новый пароль
                <input required type="password" name="new_password" minLength={8} maxLength={128} />
              </label>
              <button className="primary">Сохранить и выйти</button>
            </>
          )}
          <button type="button" className="muted" onClick={logout}>
            Выйти
          </button>
        </>
      ) : (
        <>
          <h2>{signup ? 'Регистрация' : 'Вход'}</h2>
          {signup && (
            <div className="row">
              <label>
                Имя
                <input name="first_name" required maxLength={60} />
              </label>
              <label>
                Фамилия
                <input name="last_name" required maxLength={60} />
              </label>
            </div>
          )}
          <label>
            Логин
            <input
              name="login"
              required
              pattern="[a-zA-Z0-9_]{3,40}"
              placeholder="От 3 букв латиницы, цифр или _"
              autoComplete="username"
            />
          </label>
          <label>
            Пароль
            <input
              required
              type="password"
              name="password"
              minLength={8}
              maxLength={128}
              placeholder="От 8 символов"
              autoComplete={signup ? 'new-password' : 'current-password'}
            />
          </label>
          <button className="primary">{signup ? 'Зарегистрироваться' : 'Войти'}</button>
          <button type="button" className="link" onClick={() => setSignup(!signup)}>
            {signup ? 'Уже есть аккаунт? Войти' : 'Создать аккаунт'}
          </button>
        </>
      )}
    </form>
  )
}

function Import({ select, run }) {
  const [results, setResults] = useState(null)
  const [loading, setLoading] = useState(false)
  function search(e) {
    e.preventDefault()
    const query = e.target.elements.q.value.trim()
    if (!query) return
    run(async () => {
      setLoading(true)
      try {
        setResults(await api('/external?q=' + encodeURIComponent(query)))
      } finally {
        setLoading(false)
      }
    })
  }
  return (
    <form onSubmit={search}>
      <div className="row">
        <input
          name="q"
          placeholder="Поиск в Open Library"
          aria-label="Поиск в Open Library"
          required
          maxLength={200}
        />
        <button className="primary" disabled={loading}>
          <Search size={16} /> {loading ? 'Ищем…' : 'Найти'}
        </button>
      </div>
      {results?.length === 0 && <span>Ничего не найдено</span>}
      {results?.map((b) => (
        <div key={b.url} className="import">
          <button type="button" className="link" onClick={() => select(b)}>
            {b.title} · {b.author} {b.year}
          </button>
          <a target="_blank" rel="noreferrer" href={b.url} aria-label="Открыть источник">
            <ExternalLink size={16} />
          </a>
        </div>
      ))}
    </form>
  )
}

export function Editor({ book, done, run }) {
  const [draft, setDraft] = useState(book || {})
  const year = new Date().getFullYear()
  function field(key) {
    return { value: draft[key] ?? '', onChange: (e) => setDraft({ ...draft, [key]: e.target.value }) }
  }
  function submit(e) {
    e.preventDefault()
    const { title, author, category, description, content, birth_year, year } = draft
    const data = {
      title,
      author,
      category,
      description,
      content,
      year: Number(year),
      birth_year: birth_year ? Number(birth_year) : null,
    }
    run(async () => {
      await api(book ? '/books/' + book.id : '/books', book ? 'PUT' : 'POST', data)
      done()
    })
  }
  return (
    <>
      <h2>{book ? 'Редактировать книгу' : 'Добавить книгу'}</h2>
      {!book && <Import run={run} select={(b) => setDraft({ ...draft, ...b, birth_year: '' })} />}
      <form onSubmit={submit}>
        <label>
          Название
          <input required maxLength={200} {...field('title')} />
        </label>
        <div className="row">
          <label>
            Автор
            <input required maxLength={200} {...field('author')} />
          </label>
          <label>
            Год рождения
            <input
              type="number"
              min="1"
              max={year}
              placeholder="Необязательно"
              {...field('birth_year')}
            />
          </label>
        </div>
        <div className="row">
          <label>
            Категория
            <input required maxLength={200} {...field('category')} list="categories" />
          </label>
          <label>
            Год издания
            <input required type="number" min="1" max={year} {...field('year')} />
          </label>
        </div>
        <label>
          Описание
          <textarea required maxLength={4000} {...field('description')} />
        </label>
        <label>
          Текст книги
          <textarea
            rows="5"
            maxLength={2000000}
            placeholder="Необязательно"
            {...field('content')}
          />
        </label>
        <button className="primary">Сохранить</button>
      </form>
    </>
  )
}
