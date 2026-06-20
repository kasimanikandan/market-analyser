'use client'
import { useState } from 'react'
import { TrendingUp, TrendingDown, Target, BarChart2 } from 'lucide-react'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Badge } from '@/components/ui/badge'
import { Skeleton } from '@/components/ui/skeleton'
import { cn } from '@/lib/utils'
import { usePerformanceSummary, usePerformanceHistory } from '@/hooks/usePerformance'

const HORIZONS = [
  { label: '1W', value: '1w' },
  { label: '1M', value: '1m' },
  { label: '3M', value: '3m' },
]

function SummaryCard({
  label,
  value,
  sub,
  icon: Icon,
  colorClass,
}: {
  label: string
  value: string
  sub?: string
  icon: React.ComponentType<{ className?: string }>
  colorClass: string
}) {
  return (
    <Card>
      <CardContent className="p-5 flex items-start gap-4">
        <div className={cn('w-10 h-10 rounded-lg flex items-center justify-center flex-shrink-0', colorClass)}>
          <Icon className="w-5 h-5" />
        </div>
        <div>
          <p className="text-xs text-text-muted mb-0.5">{label}</p>
          <p className="text-2xl font-bold text-text-primary">{value}</p>
          {sub && <p className="text-xs text-text-muted mt-0.5">{sub}</p>}
        </div>
      </CardContent>
    </Card>
  )
}

function ActionBadge({ action }: { action: string }) {
  const a = action?.toUpperCase()
  if (a === 'BUY') return <Badge variant="success">BUY</Badge>
  if (a === 'SELL') return <Badge variant="danger">SELL</Badge>
  return <Badge variant="muted">{a ?? '—'}</Badge>
}

export default function PerformancePage() {
  const [horizon, setHorizon] = useState('1m')
  const [page] = useState(1)

  const { data: summary, isLoading: summaryLoading } = usePerformanceSummary()
  const { data: history, isLoading: historyLoading } = usePerformanceHistory(horizon, page)

  const picks: any[] = history?.items ?? []

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-text-primary">Performance Tracking</h1>
        <p className="text-sm text-text-muted mt-1">Track how AI recommendations have performed over time</p>
      </div>

      {/* Summary cards */}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        {summaryLoading ? (
          Array.from({ length: 3 }).map((_, i) => <Skeleton key={i} className="h-24 w-full" />)
        ) : (
          <>
            <SummaryCard
              label="Overall Hit Rate"
              value={summary?.hit_rate != null ? `${summary.hit_rate.toFixed(1)}%` : '—'}
              sub="Profitable picks"
              icon={Target}
              colorClass="bg-primary/10 text-primary"
            />
            <SummaryCard
              label="Avg. Return"
              value={summary?.avg_return != null ? `${summary.avg_return > 0 ? '+' : ''}${summary.avg_return.toFixed(2)}%` : '—'}
              sub="Per pick"
              icon={summary?.avg_return >= 0 ? TrendingUp : TrendingDown}
              colorClass={summary?.avg_return >= 0 ? 'bg-success/10 text-success' : 'bg-danger/10 text-danger'}
            />
            <SummaryCard
              label="Total Tracked Picks"
              value={summary?.total_picks != null ? String(summary.total_picks) : '—'}
              sub="Across all markets"
              icon={BarChart2}
              colorClass="bg-warning/10 text-warning"
            />
          </>
        )}
      </div>

      {/* History table */}
      <Card>
        <CardHeader className="pb-3">
          <div className="flex items-center justify-between">
            <CardTitle className="text-base">Pick History</CardTitle>
            <div className="flex gap-1">
              {HORIZONS.map((h) => (
                <button
                  key={h.value}
                  onClick={() => setHorizon(h.value)}
                  className={cn(
                    'px-3 py-1 rounded text-xs font-medium border transition-colors',
                    horizon === h.value
                      ? 'bg-primary/10 border-primary text-primary'
                      : 'border-border text-text-muted hover:text-text-primary'
                  )}
                >
                  {h.label}
                </button>
              ))}
            </div>
          </div>
        </CardHeader>
        <CardContent>
          {historyLoading ? (
            <div className="space-y-3">
              {Array.from({ length: 5 }).map((_, i) => (
                <Skeleton key={i} className="h-12 w-full" />
              ))}
            </div>
          ) : picks.length === 0 ? (
            <div className="text-center py-12">
              <BarChart2 className="w-12 h-12 text-text-muted mx-auto mb-3 opacity-40" />
              <p className="text-sm text-text-muted">No picks found for this period</p>
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead>
                  <tr className="border-b border-border text-xs text-text-muted">
                    <th className="text-left py-2 pr-4 font-medium">Ticker</th>
                    <th className="text-left py-2 pr-4 font-medium">Action</th>
                    <th className="text-right py-2 pr-4 font-medium">Entry Price</th>
                    <th className="text-right py-2 pr-4 font-medium">Current Price</th>
                    <th className="text-right py-2 pr-4 font-medium">Return</th>
                    <th className="text-center py-2 font-medium">Result</th>
                  </tr>
                </thead>
                <tbody>
                  {picks.map((pick: any, idx: number) => {
                    const returnPct = pick.return_pct ?? 0
                    const profitable = returnPct > 0
                    return (
                      <tr key={pick.id ?? idx} className="border-b border-border/50 hover:bg-surface/50 transition-colors">
                        <td className="py-3 pr-4 font-semibold text-text-primary">{pick.ticker}</td>
                        <td className="py-3 pr-4">
                          <ActionBadge action={pick.action} />
                        </td>
                        <td className="py-3 pr-4 text-right text-text-muted">
                          {pick.entry_price != null ? `₹${pick.entry_price.toFixed(2)}` : '—'}
                        </td>
                        <td className="py-3 pr-4 text-right text-text-muted">
                          {pick.current_price != null ? `₹${pick.current_price.toFixed(2)}` : '—'}
                        </td>
                        <td className={cn('py-3 pr-4 text-right font-medium', profitable ? 'text-success' : 'text-danger')}>
                          {returnPct > 0 ? '+' : ''}{returnPct.toFixed(2)}%
                        </td>
                        <td className="py-3 text-center">
                          {profitable ? (
                            <Badge variant="success">Win</Badge>
                          ) : (
                            <Badge variant="danger">Loss</Badge>
                          )}
                        </td>
                      </tr>
                    )
                  })}
                </tbody>
              </table>
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  )
}
