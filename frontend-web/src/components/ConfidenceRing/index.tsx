import { RadialBarChart, RadialBar, ResponsiveContainer } from 'recharts'
import { getConfidenceColor } from '@/lib/utils'

interface ConfidenceRingProps {
  confidence: number
  size?: number
}

export function ConfidenceRing({ confidence, size = 80 }: ConfidenceRingProps) {
  const color = getConfidenceColor(confidence)
  const data = [{ value: confidence, fill: color }]
  return (
    <div className="relative" style={{ width: size, height: size }}>
      <ResponsiveContainer width="100%" height="100%">
        <RadialBarChart
          innerRadius="70%"
          outerRadius="100%"
          data={data}
          startAngle={90}
          endAngle={-270}
        >
          <RadialBar dataKey="value" background={{ fill: '#334155' }} cornerRadius={4} />
        </RadialBarChart>
      </ResponsiveContainer>
      <div className="absolute inset-0 flex items-center justify-center">
        <span className="text-xs font-bold" style={{ color }}>{confidence}%</span>
      </div>
    </div>
  )
}
