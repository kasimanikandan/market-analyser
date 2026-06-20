import { useQuery } from '@tanstack/react-query'
import { apiClient } from '@/lib/apiClient'

export function useLatestAnalysis(exchange?: string) {
  return useQuery({
    queryKey: ['analysis', 'latest', exchange],
    queryFn: () => apiClient.analysis.getLatest(exchange),
    staleTime: 5 * 60 * 1000,
    refetchOnWindowFocus: false,
  })
}

export function useAnalysisHistory(page = 1) {
  return useQuery({
    queryKey: ['analysis', 'history', page],
    queryFn: () => apiClient.analysis.getHistory(page),
    staleTime: 2 * 60 * 1000,
  })
}

export function useAnalysisById(runId: string) {
  return useQuery({
    queryKey: ['analysis', runId],
    queryFn: () => apiClient.analysis.getById(runId),
    enabled: !!runId,
  })
}
