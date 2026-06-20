'use client'
import { useState } from 'react'
import { format } from 'date-fns'
import { CheckCircle, XCircle, Clock, Loader2, ChevronRight } from 'lucide-react'
import { Card, CardContent } from '@/components/ui/card'
import { Badge } from '@/components/ui/badge'
import { Skeleton } from '@/components/ui/skeleton'
import { useAnalysisHistory } from '@/hooks/useRecommendations'
import { Button } from '@/components/ui/button'
import { useRouter } from 'next/navigation'

const statusIcon = {
  pending: <Clock className="w-4 h-4 text-text-muted" />,
  running: <Loader2 className="w-4 h-4 text-primary animate-spin" />,
  completed: <CheckCircle className="w-4 h-4 text-success" />,
  failed: <XCircle className="w-4 h-4 text-danger" />,
}

const statusBadge = {
  pending: 'muted' as const,
  running: 'default' as const,
  completed: 'success' as const,
  failed: 'danger' as const,
}

export default function HistoryPage() {
  const [page, setPage] = useState(1)
  const { data, isLoading } = useAnalysisHistory(page)
  const router = useRouter()

  return (
    <div className="max-w-4xl mx-auto">
      <div className="mb-6">
        <h1 className="text-2xl font-bold text-text-primary">Analysis History</h1>
        <p className="text-sm text-text-muted mt-1">All past market analysis runs</p>
      </div>

      {isLoading && (
        <div className="space-y-3">
          {Array.from({ length: 8 }).map((_, i) => (
            <Skeleton key={i} className="h-20 w-full" />
          ))}
        </div>
      )}

      <div className="space-y-3">
        {data?.items?.map((run) => (
          <Card
            key={run.run_id}
            className="hover:ring-1 hover:ring-primary/20 transition-all cursor-pointer"
            onClick={() => router.push(`/history/${run.run_id}`)}
          >
            <CardContent className="p-4 flex items-center gap-4">
              {statusIcon[run.status]}
              <div className="flex-1">
                <div className="flex items-center gap-2">
                  <span className="font-medium text-text-primary text-sm">{run.exchange}</span>
                  <Badge variant={statusBadge[run.status]}>{run.status}</Badge>
                  {run.result?.top_10?.length ? (
                    <span className="text-xs text-text-muted">
                      {run.result.top_10.length} recommendations
                    </span>
                  ) : null}
                </div>
                <p className="text-xs text-text-muted mt-0.5">
                  {format(new Date(run.created_at), 'MMM d, yyyy — h:mm a')}
                  {run.result?.duration_seconds
                    ? ` · ${run.result.duration_seconds.toFixed(1)}s`
                    : ''}
                </p>
              </div>
              <ChevronRight className="w-4 h-4 text-text-muted" />
            </CardContent>
          </Card>
        ))}
      </div>

      {!isLoading && !data?.items?.length && (
        <Card>
          <CardContent className="p-12 text-center">
            <p className="text-text-muted">
              No analysis runs yet. Go to the dashboard to run your first analysis.
            </p>
          </CardContent>
        </Card>
      )}

      {data && data.total > 20 && (
        <div className="flex justify-center gap-2 mt-6">
          <Button
            variant="outline"
            size="sm"
            disabled={page <= 1}
            onClick={() => setPage((p) => p - 1)}
          >
            Previous
          </Button>
          <span className="text-sm text-text-muted self-center">Page {page}</span>
          <Button
            variant="outline"
            size="sm"
            disabled={page * 20 >= data.total}
            onClick={() => setPage((p) => p + 1)}
          >
            Next
          </Button>
        </div>
      )}
    </div>
  )
}
