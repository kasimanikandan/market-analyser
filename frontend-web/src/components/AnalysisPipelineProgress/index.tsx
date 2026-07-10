'use client'
import { CheckCircle, XCircle, Loader2, Circle } from 'lucide-react'
import { PipelineStep } from '@/types/api'
import { cn } from '@/lib/utils'

interface AnalysisPipelineProgressProps {
  steps: PipelineStep[]
}

const statusIcon = {
  pending: <Circle className="w-4 h-4 text-text-muted" />,
  running: <Loader2 className="w-4 h-4 text-primary animate-spin" />,
  complete: <CheckCircle className="w-4 h-4 text-success" />,
  failed: <XCircle className="w-4 h-4 text-danger" />,
}

const stepBarColor = {
  pending: 'bg-border',
  running: 'bg-primary',
  complete: 'bg-success',
  failed: 'bg-danger',
}

const stepLabel = {
  pending: '0%',
  running: '...',
  complete: '100%',
  failed: '—',
}

function StepProgressBar({ status }: { status: PipelineStep['status'] }) {
  if (status === 'pending') {
    return (
      <div className="w-full bg-border rounded-full h-1 mt-1.5">
        <div className="h-1 rounded-full w-0" />
      </div>
    )
  }
  if (status === 'running') {
    return (
      <div className="w-full bg-border rounded-full h-1 mt-1.5 overflow-hidden">
        <div className="h-1 rounded-full bg-primary w-1/3 animate-slide" />
      </div>
    )
  }
  return (
    <div className="w-full bg-border rounded-full h-1 mt-1.5">
      <div className={cn('h-1 rounded-full w-full transition-all duration-500', stepBarColor[status])} />
    </div>
  )
}

export function AnalysisPipelineProgress({ steps }: AnalysisPipelineProgressProps) {
  const completed = steps.filter((s) => s.status === 'complete').length
  const total = steps.length
  const progress = (completed / total) * 100

  return (
    <div className="space-y-3">
      {/* Overall progress */}
      <div className="flex justify-between text-xs text-text-muted mb-1">
        <span>Analysis Progress</span>
        <span>{Math.round(progress)}% ({completed}/{total} steps)</span>
      </div>
      <div className="w-full bg-border rounded-full h-1.5 mb-4">
        <div
          className="bg-primary h-1.5 rounded-full transition-all duration-500"
          style={{ width: `${progress}%` }}
        />
      </div>

      {/* Per-step rows */}
      <div className="space-y-3">
        {steps.map((step) => (
          <div key={step.name} className={cn('text-sm', step.status === 'pending' ? 'opacity-40' : '')}>
            <div className="flex items-center justify-between gap-2">
              <div className="flex items-center gap-2 min-w-0">
                {statusIcon[step.status]}
                <span className={cn('truncate', step.status === 'running' ? 'text-primary font-medium' : 'text-text-primary')}>
                  {step.name}
                </span>
              </div>
              <span className="text-xs text-text-muted shrink-0 w-7 text-right">
                {stepLabel[step.status]}
              </span>
            </div>
            <StepProgressBar status={step.status} />
          </div>
        ))}
      </div>
    </div>
  )
}
