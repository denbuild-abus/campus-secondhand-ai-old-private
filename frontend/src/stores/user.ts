import { defineStore } from 'pinia'
import { authApi } from '@/api'
import { TOKEN_KEY, USER_KEY } from '@/api/http'
import type { LoginPayload, RegisterPayload, User } from '@/types'

function readStoredUser(): User | null {
  try {
    const raw = localStorage.getItem(USER_KEY)
    if (!raw) return null
    const parsed = JSON.parse(raw) as Partial<User> | null
    if (parsed && typeof parsed.id === 'number' && typeof parsed.username === 'string') {
      return parsed as User
    }
  } catch {
    // 忽略损坏的本地缓存
  }
  return null
}

interface UserState {
  token: string
  user: User | null
}

export const useUserStore = defineStore('user', {
  state: (): UserState => ({
    token: localStorage.getItem(TOKEN_KEY) || '',
    user: readStoredUser(),
  }),
  getters: {
    isLoggedIn: (state): boolean => Boolean(state.token),
    displayName: (state): string => state.user?.nickname || state.user?.username || '同学',
    avatarUrl: (state): string => state.user?.avatarUrl || '',
  },
  actions: {
    setAuth(token: string, user: User) {
      this.token = token
      this.user = user
      localStorage.setItem(TOKEN_KEY, token)
      localStorage.setItem(USER_KEY, JSON.stringify(user))
    },
    clearAuth() {
      this.token = ''
      this.user = null
      localStorage.removeItem(TOKEN_KEY)
      localStorage.removeItem(USER_KEY)
    },
    async login(payload: LoginPayload): Promise<User> {
      const result = await authApi.login(payload)
      this.setAuth(result.token, result.user)
      return result.user
    },
    async register(payload: RegisterPayload): Promise<User> {
      const result = await authApi.register(payload)
      this.setAuth(result.token, result.user)
      return result.user
    },
    async fetchMe(): Promise<User | null> {
      if (!this.token) return null
      const user = await authApi.me()
      this.user = user
      localStorage.setItem(USER_KEY, JSON.stringify(user))
      return user
    },
  },
})

