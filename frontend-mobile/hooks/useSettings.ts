import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { apiClient } from '../lib/apiClient'
import { UserSettings } from '../types/api'

export function useSettings() {
  return useQuery({
    queryKey: ['settings'],
    queryFn: () => apiClient.settings.get(),
    staleTime: 10 * 60 * 1000,
  })
}

export function useUpdateSettings() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (data: Partial<UserSettings>) => apiClient.settings.update(data),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['settings'] }),
  })
}
