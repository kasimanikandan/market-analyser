'use client'
import { useState, useEffect, useCallback } from 'react'
import { PipelineStep } from '@/types/api'

const WS_URL = process.env.NEXT_PUBLIC_WS_URL ?? 'ws://localhost:8000'

const INITIAL_STEPS: PipelineStep[] = [
  { name: 'Market Status Check', status: 'pending' },
  { name: 'Data Collection', status: 'pending' },
  { name: 'Technical Analysis', status: 'pending' },
  { name: 'Fundamental Analysis', status: 'pending' },
  { name: 'Sentiment Analysis', status: 'pending' },
  { name: 'AI Prediction Engine', status: 'pending' },
  { name: 'Report Generation', status: 'pending' },
]

export function useAnalysisPipeline(runId?: string, onComplete?: () => void) {
  const [steps, setSteps] = useState<PipelineStep[]>(INITIAL_STEPS)
  const [connected, setConnected] = useState(false)

  useEffect(() => {
    if (!runId) return
    const token = localStorage.getItem('access_token')
    const ws = new WebSocket(`${WS_URL}/ws/pipeline/${runId}?token=${token}`)
    ws.onopen = () => setConnected(true)
    ws.onclose = () => setConnected(false)
    ws.onmessage = (e) => {
      const event = JSON.parse(e.data as string) as { type: string; step?: string; status?: string }
      if (event.type === 'step_update' && event.step) {
        setSteps((prev) =>
          prev.map((s) =>
            s.name === event.step ? { ...s, status: (event.status as PipelineStep['status']) ?? s.status } : s
          )
        )
      } else if (event.type === 'run_complete') {
        onComplete?.()
      }
    }
    return () => ws.close()
  }, [runId, onComplete])

  const reset = useCallback(() => setSteps(INITIAL_STEPS), [])
  return { steps, connected, reset }
}
