'use client'
import { motion } from 'framer-motion'
import { TrendingUp, TrendingDown, Minus, ChevronRight } from 'lucide-react'
import { Card, CardContent } from '@/components/ui/card'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { ConfidenceRing } from '@/components/ConfidenceRing'
import { StockPrediction } from '@/types/api'
import { formatCurrency, cn } from '@/lib/utils'

interface RecommendationCardProps {
  rank: number
  prediction: StockPrediction
  onExpand?: () => void
}

const actionConfig = {
  Buy: { variant: 'success' as const, icon: TrendingUp },
  Hold: { variant: 'warning' as const, icon: Minus },
  Watch: { variant: 'muted' as const, icon: Minus },
  Avoid: { variant: 'danger' as const, icon: TrendingDown },
}

const riskConfig = {
  Low: 'success' as const,
  Medium: 'warning' as const,
  High: 'danger' as const,
}

export function RecommendationCard({ rank, prediction, onExpand }: RecommendationCardProps) {
  const action = actionConfig[prediction.action] ?? actionConfig.Hold
  const ActionIcon = action.icon
  const priceChangePercent = ((prediction.price_target_1m - prediction.current_price) / prediction.current_price) * 100

  return (
    <motion.div
      initial={{ opacity: 0, y: 20 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ delay: rank * 0.05 }}
    >
      <Card className="hover:shadow-lg hover:ring-1 hover:ring-primary/20 transition-all cursor-pointer group">
        <CardContent className="p-5">
          <div className="flex items-start justify-between gap-4">
            {/* Rank + Confidence */}
            <div className="flex items-center gap-3">
              <div className="flex-shrink-0 w-8 h-8 rounded-full bg-primary/10 flex items-center justify-center">
                <span className="text-xs font-bold text-primary">#{rank}</span>
              </div>
              <ConfidenceRing confidence={prediction.confidence} size={64} />
            </div>

            {/* Main info */}
            <div className="flex-1 min-w-0">
              <div className="flex items-center gap-2 flex-wrap">
                <span className="font-mono text-sm font-bold text-text-primary">{prediction.ticker}</span>
                <Badge variant={action.variant}>
                  <ActionIcon className="w-3 h-3 mr-1" />
                  {prediction.action}
                </Badge>
                <Badge variant={riskConfig[prediction.risk_level]}>{prediction.risk_level} Risk</Badge>
              </div>
              <p className="text-xs text-text-muted mt-0.5 truncate">{prediction.company_name}</p>
              <p className="text-xs text-text-muted">{prediction.sector} · {prediction.exchange}</p>

              <div className="mt-3 flex items-center gap-4">
                <div>
                  <p className="text-xs text-text-muted">Current</p>
                  <p className="text-sm font-semibold text-text-primary font-mono">
                    {formatCurrency(prediction.current_price, prediction.currency)}
                  </p>
                </div>
                <div>
                  <p className="text-xs text-text-muted">1M Target</p>
                  <p className={cn('text-sm font-semibold font-mono', priceChangePercent >= 0 ? 'text-success' : 'text-danger')}>
                    {formatCurrency(prediction.price_target_1m, prediction.currency)}
                    <span className="text-xs ml-1">
                      ({priceChangePercent >= 0 ? '+' : ''}{priceChangePercent.toFixed(1)}%)
                    </span>
                  </p>
                </div>
                <div>
                  <p className="text-xs text-text-muted">Stop Loss</p>
                  <p className="text-sm font-semibold text-danger font-mono">
                    {formatCurrency(prediction.stop_loss, prediction.currency)}
                  </p>
                </div>
              </div>

              <p className="mt-2 text-xs text-text-muted line-clamp-2">{prediction.rationale}</p>
            </div>

            {/* Expand */}
            <Button
              variant="ghost"
              size="icon"
              onClick={onExpand}
              className="flex-shrink-0 opacity-0 group-hover:opacity-100 transition-opacity"
            >
              <ChevronRight className="w-4 h-4" />
            </Button>
          </div>
        </CardContent>
      </Card>
    </motion.div>
  )
}
