import React, { useEffect, useRef, useState } from 'react'
import { UserRound, X } from 'lucide-react'
import Catalog from './Catalog'
import { api, signOut } from './api'
import { Account, Editor } from './Forms'
import Details from './Details'

const tabs = {
  catalog: 'Каталог',
  favorite: 'Избранное',
  finished: 'Прочитано',
  recommendations: 'Рекомендации',
}
const initial = { q: '', category: '', year: '', page: 1 }

export default function App() {
  const [user, setUser] = useState(null)
  const [tab, setTab] = useState('catalog')
  const [filters, setFilters] = useState(initial)
  const [shelf, setShelf] = useState({})
  const [modal, setModal] = useState(null)
  const [error, setError] = useState('')
  const [version, setVersion] = useState(0)
  const dialog = useRef(null)
  const reload = () => setVersion((v) => v + 1)
  function show(next) {
    setError('')
    if (next === 'editor' && !user) next = 'account'
    setModal(next)
  }
  function navigate(key) {
    if (key !== 'catalog' && !user) return show('account')
    setTab(key)
    setFilters(initial)
    show(null)
  }
  function logout() {
    signOut()
    setUser(null)
    setShelf({})
    navigate('catalog')
  }
  async function run(action) {
    setError('')
    try {
      await action()
    } catch (e) {
      setError(e.message)
    }
  }
  useEffect(() => {
    if (sessionStorage.getItem('tokens')) run(async () => setUser(await api('/auth/me')))
    window.addEventListener('expired', logout)
    return () => window.removeEventListener('expired', logout)
  }, [])
  useEffect(() => {
    // первое подключение уже сопровождается загрузкой каталога
    let reconnecting = false
    const stream = new EventSource('/api/events')
    stream.onerror = () => {
      reconnecting = true
    }
    stream.addEventListener('ready', () => {
      if (reconnecting) reload()
      reconnecting = false
    })
    stream.onmessage = (event) => {
      const { action, id } = JSON.parse(event.data)
      setModal((current) => {
        if (current?.id !== id) return current
        return action === 'deleted' ? null : { id, updated: Date.now() }
      })
      reload()
    }
    return () => stream.close()
  }, [])
  useEffect(() => {
    if (modal && !dialog.current.open) dialog.current.showModal()
  }, [modal])
  useEffect(() => {
    if (!user) return
    let active = true
    api('/shelf')
      .then((items) => {
        if (active) setShelf(Object.fromEntries(items.map((item) => [item.book_id, item])))
      })
      .catch((e) => setError(e.message))
    return () => {
      active = false
    }
  }, [user, version])
  function toggle(section, id) {
    if (!user) return show('account')
    run(async () => {
      await api('/shelf/' + section + '/' + id, shelf[id]?.[section] ? 'DELETE' : 'PUT')
      reload()
    })
  }
  function done() {
    navigate('catalog')
    reload()
  }
  const alert = error && <p role="alert">{error}</p>
  return (
    <>
      <header>
        <div className="wrap bar">
          <button className="brand" onClick={() => navigate('catalog')}>
            <img src="/elibrary.svg" alt="" />
            elibrary
          </button>
          <nav>
            {Object.entries(tabs).map(([key, title]) => (
              <button key={key} className={tab === key ? 'active' : ''} onClick={() => navigate(key)}>
                {title}
              </button>
            ))}
          </nav>
          <button className="account" onClick={() => show('account')}>
            <UserRound />
            {user?.login || 'Войти'}
          </button>
        </div>
      </header>
      <Catalog
        tab={tab}
        title={tabs[tab]}
        filters={filters}
        setFilters={setFilters}
        shelf={shelf}
        show={show}
        toggle={toggle}
        navigate={navigate}
        version={version}
        alert={!modal && alert}
        setError={setError}
      />
      {modal && (
        <dialog
          ref={dialog}
          onCancel={() => show(null)}
          onClick={(e) => {
            if (e.target === dialog.current) show(null)
          }}
          className={modal === 'account' ? 'compact' : ''}
        >
          <div className="inside">
            <button aria-label="Закрыть" className="close" onClick={() => show(null)}>
              <X />
            </button>
            {modal === 'account' ? (
              <Account
                user={user}
                logout={logout}
                onLogin={(u) => {
                  setUser(u)
                  show(null)
                }}
                run={run}
              />
            ) : modal === 'editor' || modal.edit ? (
              <Editor book={modal.edit} done={done} run={run} />
            ) : (
              <Details
                id={modal.id}
                updated={modal.updated}
                user={user}
                flags={shelf[modal.id] || {}}
                toggle={toggle}
                login={() => show('account')}
                edit={(edit) => show({ edit })}
                done={done}
                reload={reload}
                run={run}
              />
            )}
            {alert}
          </div>
        </dialog>
      )}
    </>
  )
}
