'use client'
import { useState, useCallback } from 'react'
import { RefreshCw, Play, BarChart3 } from 'lucide-react'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { Button } from '@/components/ui/button'
import { RecommendationCard } from '@/components/RecommendationCard'
import { AnalysisPipelineProgress } from '@/components/AnalysisPipelineProgress'
import { Skeleton } from '@/components/ui/skeleton'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Badge } from '@/components/ui/badge'
import { useLatestAnalysis } from '@/hooks/useRecommendations'
import { useAnalysisPipeline } from '@/hooks/useAnalysisPipeline'
import { useSettings } from '@/hooks/useSettings'
import { apiClient } from '@/lib/apiClient'
import { SUPPORTED_EXCHANGES } from '@/types/api'
import { format } from 'date-fns'

export default function DashboardPage() {
  const { data: settings } = useSettings()
  const [selectedExchange, setSelectedExchange] = useState<string>('NSE')
  const { data: analysis, isLoading, error } = useLatestAnalysis(selectedExchange)
  const [activeRunId, setActiveRunId] = useState<string | undefined>()
  const qc = useQueryClient()
  const onPipelineComplete = useCallback(() => {
    qc.invalidateQueries({ queryKey: ['analysis'] })
    setActiveRunId(undefined)
  }, [qc])
  const { steps, reset } = useAnalysisPipeline(activeRunId, onPipelineComplete)

  const { mutate: triggerAnalysis, isPending: isTriggering } = useMutation({
    mutationFn: () => apiClient.analysis.trigger(selectedExchange),
    onSuccess: (data) => {
      reset()
      setActiveRunId(data.run_id)
    },
  })

  const userExchanges = settings?.markets ?? SUPPORTED_EXCHANGES.slice(0, 3)

  return (
    <div className="max-w-7xl mx-auto">
      {/* Header */}
      <div className="flex items-center justify-between mb-6">
        <div>
          <h1 className="text-2xl font-bold text-text-primary">Market Dashboard</h1>
          <p className="text-sm text-text-muted mt-1">
            {analysis
              ? `Last analysis: ${format(new Date(analysis.created_at), 'MMM d, yyyy h:mm a')}`
              : 'No analysis yet'}
          </p>
        </div>
        <div className="flex items-center gap-3">
          <div className="flex gap-1">
            {userExchanges.map((ex) => (
              <button
                key={ex}
                onClick={() => setSelectedExchange(ex)}
                className={`px-3 py-1.5 rounded text-xs font-medium transition-colors ${
                  selectedExchange === ex
                    ? 'bg-primary text-white'
                    : 'bg-surface border border-border text-text-muted hover:text-text-primary'
                }`}
              >
                {ex}
              </button>
            ))}
          </div>
          <Button
            size="sm"
            onClick={() => qc.invalidateQueries({ queryKey: ['analysis'] })}
            variant="outline"
          >
            <RefreshCw className="w-3.5 h-3.5 mr-1.5" />
            Refresh
          </Button>
          <Button size="sm" onClick={() => triggerAnalysis()} disabled={isTriggering}>
            <Play className="w-3.5 h-3.5 mr-1.5" />
            {isTriggering ? 'Starting…' : 'Run Analysis'}
          </Button>
        </div>
      </div>

      <div className="grid grid-cols-1 xl:grid-cols-4 gap-6">
        {/* Main recommendations */}
        <div className="xl:col-span-3 space-y-3">
          {/* Summary card */}
          {analysis?.result && (
            <Card className="mb-4">
              <CardContent className="p-4">
                <div className="flex items-center gap-6 flex-wrap">
                  <div className="flex items-center gap-2">
                    <BarChart3 className="w-4 h-4 text-primary" />
                    <span className="text-sm text-text-muted">Market Regime:</span>
                    <Badge>{analysis.result.market_regime}</Badge>
                  </div>
                  <div className="flex-1 text-sm text-text-muted">{analysis.result.macro_summary}</div>
                </div>
              </CardContent>
            </Card>
          )}

          {/* Loading skeletons */}
          {isLoading && (
            <div className="space-y-3">
              {Array.from({ length: 5 }).map((_, i) => (
                <Skeleton key={i} className="h-32 w-full" />
              ))}
            </div>
          )}

          {/* Error state */}
          {error && !isLoading && (
            <Card>
              <CardContent className="p-8 text-center">
                <p className="text-text-muted">No analysis data available for {selectedExchange}.</p>
                <Button className="mt-4" onClick={() => triggerAnalysis()}>
                  Run First Analysis
                </Button>
              </CardContent>
            </Card>
          )}

          {/* Recommendation cards */}
          {analysis?.result?.top_10?.map((prediction, i) => (
            <RecommendationCard key={prediction.ticker} rank={i + 1} prediction={prediction} />
          ))}

          {analysis && !analysis.result && (
            <Card>
              <CardContent className="p-8 text-center">
                <p className="text-sm text-text-muted">Analysis is {analysis.status}…</p>
                {analysis.status === 'running' && (
                  <div className="mt-4">
                    <div className="animate-spin w-6 h-6 border-2 border-primary border-t-transparent rounded-full mx-auto" />
                  </div>
                )}
              </CardContent>
            </Card>
          )}
        </div>

        {/* Right sidebar */}
        <div className="space-y-4">
          {/* Pipeline progress */}
          {activeRunId && (
            <Card>
              <CardHeader className="pb-3">
                <CardTitle className="text-sm">Analysis Pipeline</CardTitle>
              </CardHeader>
              <CardContent>
                <AnalysisPipelineProgress steps={steps} />
              </CardContent>
            </Card>
          )}

          {/* Stats */}
          {analysis?.result && (
            <Card>
              <CardHeader className="pb-3">
                <CardTitle className="text-sm">Run Stats</CardTitle>
              </CardHeader>
              <CardContent className="space-y-3">
                <div className="flex justify-between text-xs">
                  <span className="text-text-muted">Model</span>
                  <span className="text-text-primary font-mono text-xs">{analysis.result.model}</span>
                </div>
                <div className="flex justify-between text-xs">
                  <span className="text-text-muted">Duration</span>
                  <span className="text-text-primary">{analysis.result.duration_seconds?.toFixed(1)}s</span>
                </div>
                <div className="flex justify-between text-xs">
                  <span className="text-text-muted">Tokens Used</span>
                  <span className="text-text-primary">
                    {analysis.result.total_tokens_used?.toLocaleString()}
                  </span>
                </div>
              </CardContent>
            </Card>
          )}
        </div>
      </div>
    </div>
  )
}
