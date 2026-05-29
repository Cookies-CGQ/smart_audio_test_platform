const API_BASE = import.meta.env.VITE_API_BASE || ''

function buildWsBase() {
  const configured = import.meta.env.VITE_WS_BASE
  if (configured) return configured
  if (API_BASE) return API_BASE.replace(/^http/, 'ws')
  const proto = window.location.protocol === 'https:' ? 'wss:' : 'ws:'
  return `${proto}//${window.location.host}`
}

const WS_BASE = buildWsBase()

export type ApiError = {
  detail?: string
  message?: string
}

export async function apiFetch<T>(path: string, options: RequestInit = {}): Promise<T> {
  const token = localStorage.getItem('access_token')
  const headers = new Headers(options.headers || {})
  if (!(options.body instanceof FormData)) {
    headers.set('Content-Type', 'application/json')
  }
  if (token) {
    headers.set('Authorization', `Bearer ${token}`)
  }
  const res = await fetch(`${API_BASE}${path}`, { ...options, headers })
  if (!res.ok) {
    let err: ApiError = {}
    try { err = await res.json() } catch { err = { message: res.statusText } }
    throw new Error(err.detail || err.message || '请求失败')
  }
  const contentType = res.headers.get('content-type') || ''
  if (contentType.includes('application/json')) return res.json()
  return (await res.text()) as T
}

export async function downloadFile(path: string, filename: string) {
  const token = localStorage.getItem('access_token')
  const headers = new Headers()
  if (token) headers.set('Authorization', `Bearer ${token}`)
  const res = await fetch(`${API_BASE}${path}`, { headers })
  if (!res.ok) throw new Error('下载失败')
  const blob = await res.blob()
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = filename
  a.click()
  URL.revokeObjectURL(url)
}

export function buildWsUrl(path: string) {
  const token = encodeURIComponent(localStorage.getItem('access_token') || '')
  const sep = path.includes('?') ? '&' : '?'
  return `${WS_BASE}${path}${sep}token=${token}`
}

export { API_BASE, WS_BASE }
