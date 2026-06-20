import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { apiClient } from '../lib/apiClient'

export function useLatestAnalysis(exchange?: string) {
  return useQuery({
    queryKey: ['analysis', 'latest', exchange],
    queryFn: () => apiClient.analysis.getLatest(exchange),
    staleTime: 5 * 60 * 1000,
    retry: (count, err: unknown) => {
      const e = err as { status?: number }
      return e?.status !== 404 && count < 2
    },
  })
}

export function useAnalysisHistory(page = 1) {
  return useQuery({
    queryKey: ['analysis', 'history', page],
    queryFn: () => apiClient.analysis.getHistory(page),
    staleTime: 60 * 1000,
  })
}

export function useTriggerAnalysis() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (exchange: string) => apiClient.analysis.trigger(exchange),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['analysis'] }),
  })
}
