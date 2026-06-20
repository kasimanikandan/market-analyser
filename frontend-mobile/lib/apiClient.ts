import { storage } from './storage'
import { TokenResponse, User, UserSettings, AnalysisRun, UserAdminItem, UserRole } from '../types/api'

const API_BASE = process.env.EXPO_PUBLIC_API_URL ?? 'http://localhost:8000'

class ApiError extends Error {
  constructor(public status: number, public body: unknown, message: string) {
    super(message)
  }
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const token = await storage.get('access_token')
  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers: {
      'Content-Type': 'application/json',
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
      ...(options.headers as Record<string, string> ?? {}),
    },
  })
  if (!res.ok) {
    const body = await res.json().catch(() => ({}))
    throw new ApiError(res.status, body, (body as { message?: string }).message ?? `HTTP ${res.status}`)
  }
  if (res.status === 204) return undefined as T
  return res.json() as Promise<T>
}

export const apiClient = {
  auth: {
    login: (data: { email: string; password: string }) =>
      request<TokenResponse>('/api/v1/auth/login', { method: 'POST', body: JSON.stringify(data) }),
    register: (data: { email: string; password: string; full_name: string }) =>
      request<User>('/api/v1/auth/register', { method: 'POST', body: JSON.stringify(data) }),
    logout: () => request<void>('/api/v1/auth/logout', { method: 'POST' }),
    me: () => request<User>('/api/v1/auth/me'),
  },
  settings: {
    get: () => request<UserSettings>('/api/v1/settings'),
    update: (data: Partial<UserSettings>) =>
      request<UserSettings>('/api/v1/settings', { method: 'PUT', body: JSON.stringify(data) }),
  },
  analysis: {
    trigger: (exchange: string) =>
      request<{ run_id: string; status: string }>('/api/v1/analysis/trigger', {
        method: 'POST',
        body: JSON.stringify({ exchange }),
      }),
    getLatest: (exchange?: string) =>
      request<AnalysisRun>(`/api/v1/analysis/latest${exchange ? `?exchange=${exchange}` : ''}`),
    getHistory: (page = 1) =>
      request<{ items: AnalysisRun[]; total: number; page: number }>(
        `/api/v1/analysis/history?page=${page}&limit=20`
      ),
    getById: (runId: string) => request<AnalysisRun>(`/api/v1/analysis/${runId}`),
  },
  admin: {
    listUsers: (page = 1, role?: UserRole) =>
      request<{ items: UserAdminItem[]; total: number; page: number; limit: number }>(
        `/api/v1/admin/users?page=${page}&limit=20${role ? `&role=${role}` : ''}`
      ),
    updateRole: (userId: string, role: UserRole) =>
      request<UserAdminItem>(`/api/v1/admin/users/${userId}/role`, {
        method: 'PUT',
        body: JSON.stringify({ role }),
      }),
    updateStatus: (userId: string, is_active: boolean) =>
      request<UserAdminItem>(`/api/v1/admin/users/${userId}/status`, {
        method: 'PATCH',
        body: JSON.stringify({ is_active }),
      }),
  },
  notifications: {
    registerDeviceToken: (data: { fcm_token: string; device_name?: string; platform: string }) =>
      request<void>('/api/v1/notifications/device-token', { method: 'POST', body: JSON.stringify(data) }),
  },
}

export { ApiError }
