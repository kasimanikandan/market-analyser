import { useMutation, useQuery } from '@tanstack/react-query'
import { useRouter } from 'next/navigation'
import { apiClient } from '@/lib/apiClient'
import { useAuthStore } from '@/store/authStore'

export function useMe() {
  const { accessToken } = useAuthStore()
  return useQuery({
    queryKey: ['me'],
    queryFn: () => apiClient.auth.me(),
    enabled: !!accessToken,
    staleTime: 15 * 60 * 1000,
  })
}

export function useLogin() {
  const { setAuth } = useAuthStore()
  const router = useRouter()
  return useMutation({
    mutationFn: (data: { email: string; password: string }) => apiClient.auth.login(data),
    onSuccess: (tokens) => {
      setAuth(tokens.user, tokens.access_token, tokens.refresh_token ?? '')
      router.push('/dashboard')
    },
  })
}

export function useRegister() {
  const router = useRouter()
  return useMutation({
    mutationFn: (data: { email: string; password: string; full_name: string }) => apiClient.auth.register(data),
    onSuccess: () => router.push('/login?registered=1'),
  })
}

export function useLogout() {
  const { clearAuth } = useAuthStore()
  const router = useRouter()
  return useMutation({
    mutationFn: () => apiClient.auth.logout(),
    onSettled: () => {
      clearAuth()
      router.push('/login')
    },
  })
}
