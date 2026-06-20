'use client'
import { useQueryClient, useQuery } from '@tanstack/react-query'
import { RefreshCw, CheckCircle, XCircle, Database, Server, Activity, BarChart2 } from 'lucide-react'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Skeleton } from '@/components/ui/skeleton'
import { cn } from '@/lib/utils'
import { apiClient } from '@/lib/apiClient'

function useSystemHealth() {
  return useQuery({
    queryKey: ['admin', 'system', 'health'],
    queryFn: () => apiClient.admin.systemHealth(),
    refetchInterval: 30_000,
  })
}

function useAdminUsage() {
  return useQuery({
    queryKey: ['admin', 'usage'],
    queryFn: () => apiClient.admin.usage(),
  })
}

function useAdminPipelines() {
  return useQuery({
    queryKey: ['admin', 'pipelines'],
    queryFn: () => apiClient.admin.listPipelines(1),
  })
}

const SERVICE_ICONS: Record<string, React.ComponentType<{ className?: string }>> = {
  postgres: Database,
  redis: Server,
  mongodb: Database,
  celery: Activity,
}

function ServiceCard({ name, status }: { name: string; status: string }) {
  const ok = status === 'ok' || status === 'healthy' || status === 'connected'
  const Icon = SERVICE_ICONS[name.toLowerCase()] ?? Server
  return (
    <div
      className={cn(
        'flex items-center gap-3 p-4 rounded-lg border',
        ok ? 'border-success/30 bg-success/5' : 'border-danger/30 bg-danger/5'
      )}
    >
      <div className={cn('w-8 h-8 rounded flex items-center justify-center', ok ? 'bg-success/10 text-success' : 'bg-danger/10 text-danger')}>
        <Icon className="w-4 h-4" />
      </div>
      <div className="flex-1 min-w-0">
        <p className="text-sm font-medium text-text-primary capitalize">{name}</p>
        <p className={cn('text-xs', ok ? 'text-success' : 'text-danger')}>{status}</p>
      </div>
      {ok ? (
        <CheckCircle className="w-4 h-4 text-success flex-shrink-0" />
      ) : (
        <XCircle className="w-4 h-4 text-danger flex-shrink-0" />
      )}
    </div>
  )
}

function StatusBadge({ status }: { status: string }) {
  const s = status?.toLowerCase()
  if (s === 'completed' || s === 'success') return <Badge variant="success">{status}</Badge>
  if (s === 'failed' || s === 'error') return <Badge variant="danger">{status}</Badge>
  if (s === 'running' || s === 'in_progress') return <Badge variant="default">{status}</Badge>
  return <Badge variant="muted">{status}</Badge>
}

export default function AdminSystemPage() {
  const queryClient = useQueryClient()
  const { data: health, isLoading: healthLoading } = useSystemHealth()
  const { data: usage, isLoading: usageLoading } = useAdminUsage()
  const { data: pipelines, isLoading: pipelinesLoading } = useAdminPipelines()

  const refresh = () => {
    queryClient.invalidateQueries({ queryKey: ['admin', 'system', 'health'] })
    queryClient.invalidateQueries({ queryKey: ['admin', 'usage'] })
    queryClient.invalidateQueries({ queryKey: ['admin', 'pipelines'] })
  }

  const services = health ? Object.entries(health).filter(([k]) => k !== 'status') : []
  const pipelineItems: any[] = pipelines?.items ?? pipelines?.runs ?? []

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-text-primary">System Health</h1>
          <p className="text-sm text-text-muted mt-1">Monitor infrastructure services and platform usage</p>
        </div>
        <Button variant="outline" size="sm" onClick={refresh}>
          <RefreshCw className="w-4 h-4 mr-2" />
          Refresh
        </Button>
      </div>

      {/* Service status */}
      <Card>
        <CardHeader>
          <CardTitle className="text-base">Service Status</CardTitle>
        </CardHeader>
        <CardContent>
          {healthLoading ? (
            <div className="grid grid-cols-2 gap-3">
              {Array.from({ length: 4 }).map((_, i) => <Skeleton key={i} className="h-16 w-full" />)}
            </div>
          ) : services.length === 0 ? (
            <p className="text-sm text-text-muted">No health data available</p>
          ) : (
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              {services.map(([name, status]) => (
                <ServiceCard key={name} name={name} status={String(status)} />
              ))}
            </div>
          )}
        </CardContent>
      </Card>

      {/* Usage stats */}
      <Card>
        <CardHeader>
          <CardTitle className="text-base">Platform Usage</CardTitle>
        </CardHeader>
        <CardContent>
          {usageLoading ? (
            <div className="grid grid-cols-2 gap-3">
              {Array.from({ length: 4 }).map((_, i) => <Skeleton key={i} className="h-16 w-full" />)}
            </div>
          ) : !usage ? (
            <p className="text-sm text-text-muted">No usage data available</p>
          ) : (
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
              <div className="p-4 rounded-lg bg-surface border border-border">
                <p className="text-xs text-text-muted mb-1">Total Runs</p>
                <p className="text-2xl font-bold text-text-primary">{usage.total_runs ?? '—'}</p>
              </div>
              <div className="p-4 rounded-lg bg-surface border border-border">
                <p className="text-xs text-text-muted mb-1">Total Tokens</p>
                <p className="text-2xl font-bold text-text-primary">
                  {usage.total_tokens != null
                    ? usage.total_tokens >= 1_000_000
                      ? `${(usage.total_tokens / 1_000_000).toFixed(1)}M`
                      : usage.total_tokens >= 1_000
                      ? `${(usage.total_tokens / 1_000).toFixed(0)}K`
                      : String(usage.total_tokens)
                    : '—'}
                </p>
              </div>
              {usage.runs_by_status && Object.entries(usage.runs_by_status).map(([status, count]) => (
                <div key={status} className="p-4 rounded-lg bg-surface border border-border">
                  <p className="text-xs text-text-muted mb-1 capitalize">{status} Runs</p>
                  <p className="text-2xl font-bold text-text-primary">{String(count)}</p>
                </div>
              ))}
            </div>
          )}
        </CardContent>
      </Card>

      {/* Recent pipelines */}
      <Card>
        <CardHeader>
          <div className="flex items-center gap-2">
            <BarChart2 className="w-4 h-4 text-text-muted" />
            <CardTitle className="text-base">Recent Pipeline Runs</CardTitle>
          </div>
        </CardHeader>
        <CardContent>
          {pipelinesLoading ? (
            <div className="space-y-3">
              {Array.from({ length: 5 }).map((_, i) => <Skeleton key={i} className="h-12 w-full" />)}
            </div>
          ) : pipelineItems.length === 0 ? (
            <p className="text-sm text-text-muted py-6 text-center">No pipeline runs found</p>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead>
                  <tr className="border-b border-border text-xs text-text-muted">
                    <th className="text-left py-2 pr-4 font-medium">Run ID</th>
                    <th className="text-left py-2 pr-4 font-medium">User</th>
                    <th className="text-left py-2 pr-4 font-medium">Exchange</th>
                    <th className="text-left py-2 pr-4 font-medium">Status</th>
                    <th className="text-left py-2 font-medium">Started</th>
                  </tr>
                </thead>
                <tbody>
                  {pipelineItems.map((run: any) => (
                    <tr key={run.id ?? run.run_id} className="border-b border-border/50 hover:bg-surface/50 transition-colors">
                      <td className="py-3 pr-4 font-mono text-xs text-text-muted">
                        {(run.id ?? run.run_id ?? '').slice(0, 8)}…
                      </td>
                      <td className="py-3 pr-4 text-text-primary">{run.user_email ?? run.user_id ?? '—'}</td>
                      <td className="py-3 pr-4 text-text-muted">{run.exchange ?? '—'}</td>
                      <td className="py-3 pr-4">
                        <StatusBadge status={run.status ?? 'unknown'} />
                      </td>
                      <td className="py-3 text-xs text-text-muted">
                        {run.created_at ? new Date(run.created_at).toLocaleString() : '—'}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  )
}
