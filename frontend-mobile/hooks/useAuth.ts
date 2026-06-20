import { useMutation } from '@tanstack/react-query'
import { router } from 'expo-router'
import { apiClient } from '../lib/apiClient'
import { useAuthStore } from '../store/authStore'

export function useLogin() {
  const { setAuth } = useAuthStore()
  return useMutation({
    mutationFn: (data: { email: string; password: string }) => apiClient.auth.login(data),
    onSuccess: async (tokens) => {
      await setAuth(tokens.user, tokens.access_token, tokens.refresh_token)
      router.replace('/(tabs)/')
    },
  })
}

export function useRegister() {
  return useMutation({
    mutationFn: (data: { email: string; password: string; full_name: string }) =>
      apiClient.auth.register(data),
    onSuccess: () => router.replace('/(auth)/login'),
  })
}

export function useLogout() {
  const { clearAuth } = useAuthStore()
  return useMutation({
    mutationFn: () => apiClient.auth.logout(),
    onSettled: async () => {
      await clearAuth()
      router.replace('/(auth)/login')
    },
  })
}
