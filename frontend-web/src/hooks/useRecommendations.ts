import { useQuery } from '@tanstack/react-query'
import { apiClient } from '@/lib/apiClient'

export function useLatestAnalysis(exchange?: string) {
  return useQuery({
    queryKey: ['analysis', 'latest', exchange],
    queryFn: () => apiClient.analysis.getLatest(exchange),
    staleTime: 0,
    refetchOnWindowFocus: true,
    refetchInterval: (query) => {
      if (query.state.error) return false
      const status = (query.state.data as { status?: string } | undefined)?.status
      return status === 'pending' || status === 'running' ? 3000 : false
    },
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
