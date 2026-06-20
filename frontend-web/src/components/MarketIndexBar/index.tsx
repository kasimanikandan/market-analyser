'use client'
import { TrendingUp, TrendingDown } from 'lucide-react'

interface MarketIndex {
  symbol: string
  value: number
  change: number
  changePercent: number
}

const DEMO_INDICES: MarketIndex[] = [
  { symbol: 'NIFTY 50', value: 24567.89, change: 123.45, changePercent: 0.51 },
  { symbol: 'SENSEX', value: 80234.56, change: -45.23, changePercent: -0.06 },
  { symbol: 'S&P 500', value: 5847.23, change: 28.91, changePercent: 0.50 },
  { symbol: 'NASDAQ', value: 19234.56, change: 156.78, changePercent: 0.82 },
  { symbol: 'FTSE 100', value: 8234.12, change: -12.34, changePercent: -0.15 },
  { symbol: 'DAX', value: 19876.54, change: 89.23, changePercent: 0.45 },
]

export function MarketIndexBar() {
  return (
    <div className="bg-surface border-b border-border px-4 py-2 overflow-x-auto">
      <div className="flex items-center gap-6 min-w-max">
        {DEMO_INDICES.map((index) => (
          <div key={index.symbol} className="flex items-center gap-2">
            <span className="text-xs text-text-muted font-medium">{index.symbol}</span>
            <span className="text-xs font-mono font-semibold text-text-primary">
              {index.value.toLocaleString('en-US', { minimumFractionDigits: 2 })}
            </span>
            <span
              className={`flex items-center gap-0.5 text-xs font-mono ${
                index.changePercent >= 0 ? 'text-success' : 'text-danger'
              }`}
            >
              {index.changePercent >= 0 ? (
                <TrendingUp className="w-3 h-3" />
              ) : (
                <TrendingDown className="w-3 h-3" />
              )}
              {index.changePercent >= 0 ? '+' : ''}{index.changePercent.toFixed(2)}%
            </span>
          </div>
        ))}
      </div>
    </div>
  )
}
