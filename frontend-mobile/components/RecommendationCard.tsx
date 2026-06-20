import { View, Text, StyleSheet } from 'react-native'
import { StockPrediction } from '../types/api'

const ACTION_COLORS: Record<string, string> = {
  Buy: '#22C55E', Hold: '#F59E0B', Watch: '#64748B', Avoid: '#EF4444',
}
const RISK_COLORS: Record<string, string> = {
  Low: '#22C55E', Medium: '#F59E0B', High: '#EF4444',
}

interface Props {
  rank: number
  prediction: StockPrediction
}

export function RecommendationCard({ rank, prediction: p }: Props) {
  const actionColor = ACTION_COLORS[p.action] ?? '#64748B'
  const riskColor = RISK_COLORS[p.risk_level] ?? '#64748B'
  const priceChange = p.price_target_1m && p.current_price
    ? ((p.price_target_1m - p.current_price) / p.current_price * 100)
    : null

  return (
    <View style={styles.card}>
      <View style={styles.header}>
        {/* Rank */}
        <View style={styles.rank}>
          <Text style={styles.rankText}>#{rank}</Text>
        </View>

        {/* Confidence ring */}
        <View style={[styles.confidence, { borderColor: actionColor }]}>
          <Text style={[styles.confidenceText, { color: actionColor }]}>{p.confidence}%</Text>
        </View>

        {/* Ticker + name */}
        <View style={styles.tickerBlock}>
          <View style={styles.tickerRow}>
            <Text style={styles.ticker}>{p.ticker}</Text>
            <View style={[styles.actionBadge, { backgroundColor: actionColor + '20', borderColor: actionColor }]}>
              <Text style={[styles.actionText, { color: actionColor }]}>{p.action}</Text>
            </View>
            <View style={[styles.riskBadge, { backgroundColor: riskColor + '20', borderColor: riskColor }]}>
              <Text style={[styles.riskText, { color: riskColor }]}>{p.risk_level}</Text>
            </View>
          </View>
          <Text style={styles.companyName} numberOfLines={1}>{p.company_name ?? p.sector ?? ''}</Text>
        </View>
      </View>

      {/* Prices */}
      <View style={styles.priceRow}>
        <View style={styles.priceItem}>
          <Text style={styles.priceLabel}>Current</Text>
          <Text style={styles.priceValue}>
            {p.current_price != null ? `${p.currency} ${p.current_price.toFixed(2)}` : '—'}
          </Text>
        </View>
        <View style={styles.priceItem}>
          <Text style={styles.priceLabel}>1M Target</Text>
          <Text style={[styles.priceValue, priceChange != null && { color: priceChange >= 0 ? '#22C55E' : '#EF4444' }]}>
            {p.price_target_1m != null ? `${p.currency} ${p.price_target_1m.toFixed(2)}` : '—'}
            {priceChange != null ? ` (${priceChange >= 0 ? '+' : ''}${priceChange.toFixed(1)}%)` : ''}
          </Text>
        </View>
        <View style={styles.priceItem}>
          <Text style={styles.priceLabel}>Stop Loss</Text>
          <Text style={[styles.priceValue, { color: '#EF4444' }]}>
            {p.stop_loss != null ? `${p.currency} ${p.stop_loss.toFixed(2)}` : '—'}
          </Text>
        </View>
      </View>

      {/* Rationale */}
      <Text style={styles.rationale} numberOfLines={3}>{p.rationale}</Text>
    </View>
  )
}

const styles = StyleSheet.create({
  card: { backgroundColor: '#1E293B', borderRadius: 12, padding: 14, borderWidth: 1, borderColor: '#334155', marginBottom: 10 },
  header: { flexDirection: 'row', alignItems: 'center', gap: 10, marginBottom: 10 },
  rank: { width: 28, height: 28, borderRadius: 14, backgroundColor: '#0EA5E920', justifyContent: 'center', alignItems: 'center' },
  rankText: { fontSize: 11, fontWeight: '700', color: '#0EA5E9' },
  confidence: { width: 44, height: 44, borderRadius: 22, borderWidth: 3, justifyContent: 'center', alignItems: 'center' },
  confidenceText: { fontSize: 10, fontWeight: '700' },
  tickerBlock: { flex: 1 },
  tickerRow: { flexDirection: 'row', alignItems: 'center', gap: 6, flexWrap: 'wrap' },
  ticker: { fontSize: 15, fontWeight: '800', color: '#F1F5F9', fontFamily: 'monospace' },
  actionBadge: { paddingHorizontal: 6, paddingVertical: 2, borderRadius: 4, borderWidth: 1 },
  actionText: { fontSize: 10, fontWeight: '700' },
  riskBadge: { paddingHorizontal: 6, paddingVertical: 2, borderRadius: 4, borderWidth: 1 },
  riskText: { fontSize: 10, fontWeight: '600' },
  companyName: { fontSize: 11, color: '#94A3B8', marginTop: 2 },
  priceRow: { flexDirection: 'row', gap: 8, marginBottom: 10 },
  priceItem: { flex: 1 },
  priceLabel: { fontSize: 10, color: '#64748B', marginBottom: 2 },
  priceValue: { fontSize: 12, fontWeight: '600', color: '#F1F5F9', fontFamily: 'monospace' },
  rationale: { fontSize: 12, color: '#94A3B8', lineHeight: 18 },
})
