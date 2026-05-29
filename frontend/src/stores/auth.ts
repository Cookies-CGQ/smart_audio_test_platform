import { defineStore } from 'pinia'
import { apiFetch } from '../api/client'

export type User = {
  id: number
  username: string
  display_name: string
  role: 'admin' | 'user'
  is_active: boolean
  created_at: string
}

export const useAuthStore = defineStore('auth', {
  state: () => ({
    user: null as User | null,
    token: localStorage.getItem('access_token') || '',
  }),
  getters: {
    isLoggedIn: (state) => Boolean(state.token && state.user),
    isAdmin: (state) => state.user?.role === 'admin',
  },
  actions: {
    async login(username: string, password: string) {
      const data = await apiFetch<{ access_token: string; user: User }>('/api/auth/login', {
        method: 'POST',
        body: JSON.stringify({ username, password }),
      })
      this.token = data.access_token
      this.user = data.user
      localStorage.setItem('access_token', data.access_token)
    },
    async register(username: string, display_name: string, password: string) {
      const data = await apiFetch<{ access_token: string; user: User }>('/api/auth/register', {
        method: 'POST',
        body: JSON.stringify({ username, display_name, password }),
      })
      this.token = data.access_token
      this.user = data.user
      localStorage.setItem('access_token', data.access_token)
    },
    async loadMe() {
      if (!this.token) return
      try {
        this.user = await apiFetch<User>('/api/auth/me')
      } catch {
        this.logout()
      }
    },
    logout() {
      this.user = null
      this.token = ''
      localStorage.removeItem('access_token')
    },
  },
})
