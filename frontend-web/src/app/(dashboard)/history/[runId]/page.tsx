'use client'
import { use } from 'react'
import { useRouter } from 'next/navigation'
import { format } from 'date-fns'
import { ArrowLeft, CheckCircle, XCircle, Clock, Loader2, BarChart3 } from 'lucide-react'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Skeleton } from '@/components/ui/skeleton'
import { RecommendationCard } from '@/components/RecommendationCard'
import { useAnalysisById } from '@/hooks/useRecommendations'

const statusIcon = {
  pending: <Clock className="w-5 h-5 text-text-muted" />,
  running: <Loader2 className="w-5 h-5 text-primary animate-spin" />,
  completed: <CheckCircle className="w-5 h-5 text-success" />,
  failed: <XCircle className="w-5 h-5 text-danger" />,
}

const statusBadge = {
  pending: 'muted' as const,
  running: 'default' as const,
  completed: 'success' as const,
  failed: 'danger' as const,
}

interface PageProps {
  params: Promise<{ runId: string }>
}

export default function RunDetailPage({ params }: PageProps) {
  const { runId } = use(params)
  const router = useRouter()
  const { data: run, isLoading } = useAnalysisById(runId)

  if (isLoading) {
    return (
      <div className="max-w-4xl mx-auto space-y-4">
        <Skeleton className="h-10 w-40" />
        <Skeleton className="h-28 w-full" />
        <div className="space-y-3">
          {Array.from({ length: 5 }).map((_, i) => (
            <Skeleton key={i} className="h-32 w-full" />
          ))}
        </div>
      </div>
    )
  }

  if (!run) {
    return (
      <div className="max-w-4xl mx-auto">
        <Card>
          <CardContent className="p-12 text-center">
            <p className="text-text-muted">Run not found.</p>
            <Button className="mt-4" onClick={() => router.push('/history')}>
              Back to History
            </Button>
          </CardContent>
        </Card>
      </div>
    )
  }

  return (
    <div className="max-w-4xl mx-auto">
      {/* Back button */}
      <button
        onClick={() => router.push('/history')}
        className="flex items-center gap-2 text-sm text-text-muted hover:text-text-primary mb-6 transition-colors"
      >
        <ArrowLeft className="w-4 h-4" />
        Back to History
      </button>

      {/* Run header */}
      <Card className="mb-6">
        <CardContent className="p-5">
          <div className="flex items-center gap-4 flex-wrap">
            {statusIcon[run.status]}
            <div className="flex-1">
              <div className="flex items-center gap-3 flex-wrap">
                <h1 className="text-lg font-bold text-text-primary">{run.exchange} Analysis</h1>
                <Badge variant={statusBadge[run.status]}>{run.status}</Badge>
              </div>
              <p className="text-xs text-text-muted mt-1">
                Run ID: <span className="font-mono">{run.run_id}</span>
              </p>
              <p className="text-xs text-text-muted">
                Started: {format(new Date(run.created_at), 'MMM d, yyyy h:mm:ss a')}
                {run.completed_at
                  ? ` · Completed: ${format(new Date(run.completed_at), 'h:mm:ss a')}`
                  : ''}
              </p>
            </div>
            {run.result && (
              <div className="flex gap-4 text-xs">
                <div className="text-center">
                  <p className="text-text-muted">Duration</p>
                  <p className="font-semibold text-text-primary">{run.result.duration_seconds?.toFixed(1)}s</p>
                </div>
                <div className="text-center">
                  <p className="text-text-muted">Tokens</p>
                  <p className="font-semibold text-text-primary">
                    {run.result.total_tokens_used?.toLocaleString()}
                  </p>
                </div>
                <div className="text-center">
                  <p className="text-text-muted">Model</p>
                  <p className="font-semibold text-text-primary font-mono text-xs">{run.result.model}</p>
                </div>
              </div>
            )}
          </div>

          {run.error && (
            <div className="mt-3 p-3 rounded-md bg-danger/10 border border-danger/20 text-sm text-danger">
              {run.error}
            </div>
          )}
        </CardContent>
      </Card>

      {/* Market summary */}
      {run.result && (
        <Card className="mb-6">
          <CardHeader className="pb-3">
            <CardTitle className="text-sm flex items-center gap-2">
              <BarChart3 className="w-4 h-4 text-primary" />
              Market Summary
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-3">
            <div className="flex items-center gap-3">
              <span className="text-xs text-text-muted">Market Regime:</span>
              <Badge>{run.result.market_regime}</Badge>
            </div>
            <p className="text-sm text-text-muted">{run.result.macro_summary}</p>
            {Object.keys(run.result.sector_rotation).length > 0 && (
              <div>
                <p className="text-xs text-text-muted font-medium mb-2">Sector Rotation</p>
                <div className="flex flex-wrap gap-2">
                  {Object.entries(run.result.sector_rotation).map(([sector, signal]) => (
                    <div
                      key={sector}
                      className="text-xs bg-background border border-border rounded px-2 py-1"
                    >
                      <span className="text-text-muted">{sector}: </span>
                      <span className="text-text-primary font-medium">{signal}</span>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </CardContent>
        </Card>
      )}

      {/* Recommendations */}
      {run.result?.top_10 && run.result.top_10.length > 0 && (
        <div className="space-y-3">
          <h2 className="text-base font-semibold text-text-primary">
            Top {run.result.top_10.length} Recommendations
          </h2>
          {run.result.top_10.map((prediction, i) => (
            <RecommendationCard key={prediction.ticker} rank={i + 1} prediction={prediction} />
          ))}
        </div>
      )}

      {run.status === 'running' && !run.result && (
        <Card>
          <CardContent className="p-8 text-center">
            <Loader2 className="w-8 h-8 text-primary animate-spin mx-auto mb-3" />
            <p className="text-sm text-text-muted">Analysis is in progress…</p>
          </CardContent>
        </Card>
      )}
    </div>
  )
}
