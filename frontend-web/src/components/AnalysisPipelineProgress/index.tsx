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

export function AnalysisPipelineProgress({ steps }: AnalysisPipelineProgressProps) {
  const completed = steps.filter((s) => s.status === 'complete').length
  const total = steps.length
  const progress = (completed / total) * 100

  return (
    <div className="space-y-3">
      <div className="flex justify-between text-xs text-text-muted mb-1">
        <span>Analysis Progress</span>
        <span>{completed}/{total} steps</span>
      </div>
      <div className="w-full bg-border rounded-full h-1.5 mb-4">
        <div
          className="bg-primary h-1.5 rounded-full transition-all duration-500"
          style={{ width: `${progress}%` }}
        />
      </div>
      <div className="space-y-2">
        {steps.map((step) => (
          <div
            key={step.name}
            className={cn('flex items-center gap-3 text-sm', step.status === 'pending' ? 'opacity-40' : '')}
          >
            {statusIcon[step.status]}
            <span className={step.status === 'running' ? 'text-primary font-medium' : 'text-text-primary'}>
              {step.name}
            </span>
          </div>
        ))}
      </div>
    </div>
  )
}
