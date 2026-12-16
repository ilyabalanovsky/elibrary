let refreshing

export function signOut() {
  sessionStorage.removeItem('tokens')
}

export async function api(path, method = 'GET', data, retry = true) {
  const tokens = JSON.parse(sessionStorage.getItem('tokens'))
  const headers = { 'Content-Type': 'application/json' }
  if (tokens) headers.Authorization = 'Bearer ' + tokens.access_token
  const response = await fetch('/api' + path, {
    method,
    headers,
    body: JSON.stringify(data),
  })
  if (response.status === 204) return
  const result = await response.json()
  // параллельные запросы используют одно обновление сессии
  if (response.status === 401 && tokens && retry && !path.startsWith('/auth/login')) {
    // другой запрос мог уже обновить токен
    if (JSON.parse(sessionStorage.getItem('tokens'))?.access_token !== tokens.access_token) {
      return api(path, method, data, false)
    }
    if (!refreshing) {
      refreshing = api('/auth/refresh', 'POST', { refresh_token: tokens.refresh_token }, false)
        .then(saveTokens)
        .catch((error) => {
          signOut()
          window.dispatchEvent(new Event('expired'))
          throw error
        })
        .finally(() => {
          refreshing = null
        })
    }
    await refreshing
    return api(path, method, data, false)
  }
  if (!response.ok) throw new Error(result.detail || 'Запрос не выполнен')
  return result
}

export function saveTokens(tokens) {
  sessionStorage.setItem('tokens', JSON.stringify(tokens))
}
