import { TokenResponse, User, UserAdminItem, UserListResponse, UserRole, UserSettings, AnalysisRun } from '@/types/api'

const API_BASE = process.env.NEXT_PUBLIC_API_URL ?? 'http://localhost:8000'

class ApiError extends Error {
  constructor(public status: number, public body: unknown, message: string) {
    super(message)
  }
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const token = typeof window !== 'undefined' ? localStorage.getItem('access_token') : null
  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers: {
      'Content-Type': 'application/json',
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
      ...options.headers,
    },
  })
  if (!res.ok) {
    const body = await res.json().catch(() => ({}))
    if (res.status === 401 && typeof window !== 'undefined') {
      localStorage.removeItem('access_token')
      window.location.href = '/login'
    }
    throw new ApiError(res.status, body, (body as { message?: string }).message ?? `HTTP ${res.status}`)
  }
  if (res.status === 204) return undefined as T
  return res.json() as Promise<T>
}

export const apiClient = {
  auth: {
    register: (data: { email: string; password: string; full_name: string }) =>
      request<User>('/api/v1/auth/register', { method: 'POST', body: JSON.stringify(data) }),
    login: (data: { email: string; password: string }) =>
      request<TokenResponse>('/api/v1/auth/login', { method: 'POST', body: JSON.stringify(data) }),
    refresh: (refresh_token: string) =>
      request<TokenResponse>('/api/v1/auth/refresh', { method: 'POST', body: JSON.stringify({ refresh_token }) }),
    logout: () => request<void>('/api/v1/auth/logout', { method: 'POST' }),
    me: () => request<User>('/api/v1/auth/me'),
    verifyEmail: (token: string) =>
      request<void>(`/api/v1/auth/verify-email?token=${encodeURIComponent(token)}`, { method: 'POST' }),
    requestPasswordReset: (email: string) =>
      request<void>('/api/v1/auth/password/reset/request', { method: 'POST', body: JSON.stringify({ email }) }),
    confirmPasswordReset: (email: string, otp: string, new_password: string) =>
      request<void>('/api/v1/auth/password/reset/confirm', {
        method: 'POST',
        body: JSON.stringify({ email, otp, new_password }),
      }),
  },
  settings: {
    get: () => request<UserSettings>('/api/v1/settings'),
    update: (data: Partial<UserSettings>) =>
      request<UserSettings>('/api/v1/settings', { method: 'PUT', body: JSON.stringify(data) }),
  },
  analysis: {
    trigger: (exchange: string) =>
      request<{ run_id: string }>('/api/v1/analysis/trigger', { method: 'POST', body: JSON.stringify({ exchange }) }),
    getLatest: (exchange?: string) =>
      request<AnalysisRun>(`/api/v1/analysis/latest${exchange ? `?exchange=${exchange}` : ''}`),
    getHistory: (page = 1, limit = 20) =>
      request<{ items: AnalysisRun[]; total: number; page: number }>(`/api/v1/analysis/history?page=${page}&limit=${limit}`),
    getById: (runId: string) =>
      request<AnalysisRun>(`/api/v1/analysis/${runId}`),
  },
  admin: {
    listUsers: (page = 1, limit = 20, role?: UserRole) =>
      request<UserListResponse>(`/api/v1/admin/users?page=${page}&limit=${limit}${role ? `&role=${role}` : ''}`),
    getUser: (userId: string) =>
      request<UserAdminItem>(`/api/v1/admin/users/${userId}`),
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
    systemHealth: () => request<any>('/api/v1/admin/system/health'),
    usage: () => request<any>('/api/v1/admin/usage'),
    listPipelines: (page?: number) => request<any>(`/api/v1/admin/pipelines?page=${page ?? 1}`),
    triggerForUser: (userId: string, exchange: string) =>
      request<any>(`/api/v1/admin/analysis/trigger/${userId}?exchange=${exchange}`, { method: 'POST' }),
  },
  performance: {
    summary: () => request<any>('/api/v1/performance/summary'),
    history: (horizon: string, page: number) =>
      request<any>(`/api/v1/performance/history?horizon=${horizon}&page=${page}`),
  },
  notifications: {
    registerDeviceToken: (data: { fcm_token: string; device_name?: string; platform: string }) =>
      request<void>('/api/v1/notifications/device-token', { method: 'POST', body: JSON.stringify(data) }),
    unregisterDeviceToken: (fcm_token: string) =>
      request<void>('/api/v1/notifications/device-token', { method: 'DELETE', body: JSON.stringify({ fcm_token }) }),
    getVapidKey: () => request<{ public_key: string }>('/api/v1/notifications/vapid-key'),
    subscribeWebPush: (subscription: PushSubscriptionJSON) =>
      request<void>('/api/v1/notifications/web-push/subscribe', { method: 'POST', body: JSON.stringify(subscription) }),
  },
}

export { ApiError }
