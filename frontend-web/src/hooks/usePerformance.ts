import { useQuery } from '@tanstack/react-query'
import { apiClient } from '@/lib/apiClient'

export function usePerformanceSummary() {
  return useQuery({
    queryKey: ['performance', 'summary'],
    queryFn: () => apiClient.performance.summary(),
  })
}

export function usePerformanceHistory(horizon: string, page: number) {
  return useQuery({
    queryKey: ['performance', 'history', horizon, page],
    queryFn: () => apiClient.performance.history(horizon, page),
  })
}
