import { View, Text, StyleSheet, ScrollView, ActivityIndicator } from 'react-native'
import { SafeAreaView } from 'react-native-safe-area-context'
import { useLocalSearchParams } from 'expo-router'
import { useQuery } from '@tanstack/react-query'
import { format } from 'date-fns'
import { apiClient } from '../../lib/apiClient'
import { RecommendationCard } from '../../components/RecommendationCard'

const STATUS_COLORS: Record<string, string> = {
  completed: '#22C55E',
  failed: '#EF4444',
  running: '#0EA5E9',
  pending: '#94A3B8',
}

export default function RunDetailScreen() {
  const { runId } = useLocalSearchParams<{ runId: string }>()

  const { data: run, isLoading, error } = useQuery({
    queryKey: ['run', runId],
    queryFn: () => apiClient.analysis.getById(runId),
    enabled: !!runId,
  })

  if (isLoading) {
    return (
      <SafeAreaView style={styles.root} edges={['bottom']}>
        <View style={styles.center}>
          <ActivityIndicator size="large" color="#0EA5E9" />
        </View>
      </SafeAreaView>
    )
  }

  if (error || !run) {
    return (
      <SafeAreaView style={styles.root} edges={['bottom']}>
        <View style={styles.center}>
          <Text style={styles.errorText}>Failed to load run details.</Text>
        </View>
      </SafeAreaView>
    )
  }

  const statusColor = STATUS_COLORS[run.status] ?? '#94A3B8'
  const result = run.result

  return (
    <SafeAreaView style={styles.root} edges={['bottom']}>
      <ScrollView contentContainerStyle={styles.scroll} showsVerticalScrollIndicator={false}>

        {/* Metadata card */}
        <View style={styles.metaCard}>
          <View style={styles.metaRow}>
            <Text style={styles.exchangeLabel}>{run.exchange}</Text>
            <View style={[styles.badge, { backgroundColor: statusColor + '20', borderColor: statusColor }]}>
              <Text style={[styles.badgeText, { color: statusColor }]}>{run.status}</Text>
            </View>
          </View>

          <View style={styles.metaGrid}>
            <View style={styles.metaItem}>
              <Text style={styles.metaLabel}>Created</Text>
              <Text style={styles.metaValue}>{format(new Date(run.created_at), 'MMM d, yyyy')}</Text>
              <Text style={styles.metaSubValue}>{format(new Date(run.created_at), 'h:mm a')}</Text>
            </View>
            {result?.duration_seconds != null && (
              <View style={styles.metaItem}>
                <Text style={styles.metaLabel}>Duration</Text>
                <Text style={styles.metaValue}>{result.duration_seconds.toFixed(1)}s</Text>
              </View>
            )}
            {result?.total_tokens_used != null && (
              <View style={styles.metaItem}>
                <Text style={styles.metaLabel}>Tokens</Text>
                <Text style={styles.metaValue}>{result.total_tokens_used.toLocaleString()}</Text>
              </View>
            )}
            {result?.model && (
              <View style={styles.metaItem}>
                <Text style={styles.metaLabel}>Model</Text>
                <Text style={styles.metaValue} numberOfLines={1}>{result.model.split('-').slice(-2).join('-')}</Text>
              </View>
            )}
          </View>
        </View>

        {/* Error state */}
        {run.status === 'failed' && run.error && (
          <View style={styles.errorCard}>
            <Text style={styles.errorTitle}>Error</Text>
            <Text style={styles.errorBody}>{run.error}</Text>
          </View>
        )}

        {/* Market regime + macro summary */}
        {result && (
          <>
            {result.market_regime && (
              <View style={styles.section}>
                <Text style={styles.sectionTitle}>Market Regime</Text>
                <View style={styles.regimeChip}>
                  <Text style={styles.regimeText}>{result.market_regime}</Text>
                </View>
              </View>
            )}

            {result.macro_summary && (
              <View style={styles.section}>
                <Text style={styles.sectionTitle}>Macro Summary</Text>
                <View style={styles.summaryCard}>
                  <Text style={styles.summaryText}>{result.macro_summary}</Text>
                </View>
              </View>
            )}

            {/* Recommendations */}
            {result.top_10?.length > 0 && (
              <View style={styles.section}>
                <Text style={styles.sectionTitle}>
                  Top Recommendations ({result.top_10.length})
                </Text>
                {result.top_10.map((prediction, index) => (
                  <RecommendationCard
                    key={prediction.ticker}
                    rank={index + 1}
                    prediction={prediction}
                  />
                ))}
              </View>
            )}
          </>
        )}

        {/* Pending / running state */}
        {(run.status === 'pending' || run.status === 'running') && (
          <View style={styles.center}>
            <ActivityIndicator size="small" color="#0EA5E9" style={{ marginBottom: 8 }} />
            <Text style={styles.pendingText}>
              {run.status === 'running' ? 'Analysis in progress…' : 'Queued for analysis…'}
            </Text>
          </View>
        )}

      </ScrollView>
    </SafeAreaView>
  )
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: '#0F172A' },
  scroll: { padding: 16, paddingBottom: 32 },
  center: { flex: 1, justifyContent: 'center', alignItems: 'center', paddingTop: 60 },

  // Metadata
  metaCard: { backgroundColor: '#1E293B', borderRadius: 12, padding: 16, borderWidth: 1, borderColor: '#334155', marginBottom: 12 },
  metaRow: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', marginBottom: 14 },
  exchangeLabel: { fontSize: 20, fontWeight: '800', color: '#F1F5F9' },
  badge: { borderRadius: 6, borderWidth: 1, paddingHorizontal: 8, paddingVertical: 3 },
  badgeText: { fontSize: 12, fontWeight: '700' },
  metaGrid: { flexDirection: 'row', flexWrap: 'wrap', gap: 12 },
  metaItem: { minWidth: 80 },
  metaLabel: { fontSize: 10, color: '#64748B', marginBottom: 2 },
  metaValue: { fontSize: 13, fontWeight: '700', color: '#F1F5F9' },
  metaSubValue: { fontSize: 11, color: '#94A3B8' },

  // Error
  errorCard: { backgroundColor: '#EF444415', borderRadius: 10, padding: 14, borderWidth: 1, borderColor: '#EF444440', marginBottom: 12 },
  errorTitle: { fontSize: 13, fontWeight: '700', color: '#EF4444', marginBottom: 6 },
  errorBody: { fontSize: 13, color: '#FCA5A5', lineHeight: 20 },
  errorText: { color: '#94A3B8', fontSize: 15 },

  // Sections
  section: { marginBottom: 16 },
  sectionTitle: { fontSize: 14, fontWeight: '700', color: '#94A3B8', marginBottom: 10, textTransform: 'uppercase', letterSpacing: 0.5 },

  // Regime
  regimeChip: { backgroundColor: '#0EA5E920', borderRadius: 8, paddingHorizontal: 12, paddingVertical: 8, alignSelf: 'flex-start', borderWidth: 1, borderColor: '#0EA5E940' },
  regimeText: { fontSize: 14, fontWeight: '600', color: '#0EA5E9' },

  // Macro summary
  summaryCard: { backgroundColor: '#1E293B', borderRadius: 10, padding: 14, borderWidth: 1, borderColor: '#334155' },
  summaryText: { fontSize: 13, color: '#CBD5E1', lineHeight: 20 },

  // Pending
  pendingText: { fontSize: 14, color: '#94A3B8' },
})
