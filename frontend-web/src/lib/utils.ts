import { type ClassValue, clsx } from 'clsx'
import { twMerge } from 'tailwind-merge'

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs))
}

export function formatCurrency(value: number, currency = 'USD'): string {
  return new Intl.NumberFormat('en-US', { style: 'currency', currency, minimumFractionDigits: 2 }).format(value)
}

export function formatPercent(value: number): string {
  const sign = value >= 0 ? '+' : ''
  return `${sign}${value.toFixed(2)}%`
}

export function getActionColor(action: string): string {
  switch (action) {
    case 'Buy': return 'text-success'
    case 'Hold': return 'text-warning'
    case 'Watch': return 'text-text-muted'
    case 'Avoid': return 'text-danger'
    default: return 'text-text-primary'
  }
}

export function getRiskColor(risk: string): string {
  switch (risk) {
    case 'Low': return 'text-success'
    case 'Medium': return 'text-warning'
    case 'High': return 'text-danger'
    default: return 'text-text-muted'
  }
}

export function getConfidenceColor(confidence: number): string {
  if (confidence >= 80) return '#22C55E'
  if (confidence >= 60) return '#F59E0B'
  return '#EF4444'
}
