import { create } from 'zustand'
import { User } from '../types/api'
import { storage } from '../lib/storage'

interface AuthState {
  user: User | null
  accessToken: string | null
  setAuth: (user: User, accessToken: string, refreshToken: string | null) => Promise<void>
  clearAuth: () => Promise<void>
  loadFromStorage: () => Promise<void>
}

export const useAuthStore = create<AuthState>((set) => ({
  user: null,
  accessToken: null,
  setAuth: async (user, accessToken, refreshToken) => {
    await storage.set('access_token', accessToken)
    if (refreshToken) await storage.set('refresh_token', refreshToken)
    await storage.set('user', JSON.stringify(user))
    set({ user, accessToken })
  },
  clearAuth: async () => {
    await storage.delete('access_token')
    await storage.delete('refresh_token')
    await storage.delete('user')
    set({ user: null, accessToken: null })
  },
  loadFromStorage: async () => {
    const token = await storage.get('access_token')
    const userStr = await storage.get('user')
    if (token && userStr) {
      try {
        set({ accessToken: token, user: JSON.parse(userStr) })
      } catch {
        // ignore corrupt data
      }
    }
  },
}))
