import { useState } from 'react'
import {
  View, Text, StyleSheet, FlatList, RefreshControl,
  TouchableOpacity, ActivityIndicator, ScrollView,
} from 'react-native'
import { SafeAreaView } from 'react-native-safe-area-context'
import { useLatestAnalysis, useTriggerAnalysis } from '../../hooks/useRecommendations'
import { useSettings } from '../../hooks/useSettings'
import { useAuthStore } from '../../store/authStore'
import { RecommendationCard } from '../../components/RecommendationCard'

export default function DashboardScreen() {
  const { user } = useAuthStore()
  const { data: settings } = useSettings()
  const [selectedExchange, setSelectedExchange] = useState('NSE')
  const { data: run, isLoading, refetch } = useLatestAnalysis(selectedExchange)
  const { mutate: trigger, isPending: isTriggering } = useTriggerAnalysis()
  const [refreshing, setRefreshing] = useState(false)

  const userExchanges = settings?.markets ?? ['NSE', 'NASDAQ', 'BSE']

  const onRefresh = async () => {
    setRefreshing(true)
    await refetch()
    setRefreshing(false)
  }

  const top10 = run?.result?.top_10 ?? []

  return (
    <SafeAreaView style={styles.root} edges={['top']}>
      {/* Header */}
      <View style={styles.header}>
        <View>
          <Text style={styles.greeting}>Good morning, {user?.full_name?.split(' ')[0] ?? 'Investor'} 👋</Text>
          <Text style={styles.subheader}>
            {run?.result ? `Last: ${run.result.analysis_date}` : 'No analysis yet'}
          </Text>
        </View>
        <TouchableOpacity
          style={[styles.runBtn, isTriggering && styles.runBtnDisabled]}
          onPress={() => trigger(selectedExchange)}
          disabled={isTriggering}
        >
          {isTriggering ? (
            <ActivityIndicator size="small" color="#fff" />
          ) : (
            <Text style={styles.runBtnText}>▶ Run</Text>
          )}
        </TouchableOpacity>
      </View>

      {/* Exchange selector */}
      <ScrollView horizontal showsHorizontalScrollIndicator={false} style={styles.exchangeRow} contentContainerStyle={{ gap: 8, paddingHorizontal: 16 }}>
        {userExchanges.map((ex) => (
          <TouchableOpacity
            key={ex}
            style={[styles.exchip, selectedExchange === ex && styles.exchipActive]}
            onPress={() => setSelectedExchange(ex)}
          >
            <Text style={[styles.exchipText, selectedExchange === ex && styles.exchipTextActive]}>{ex}</Text>
          </TouchableOpacity>
        ))}
      </ScrollView>

      {/* Market summary */}
      {run?.result && (
        <View style={styles.summaryCard}>
          <Text style={styles.regime}>{run.result.market_regime}</Text>
          <Text style={styles.summary} numberOfLines={2}>{run.result.macro_summary}</Text>
        </View>
      )}

      {/* Recommendations */}
      {isLoading ? (
        <View style={styles.center}><ActivityIndicator size="large" color="#0EA5E9" /></View>
      ) : top10.length === 0 ? (
        <View style={styles.center}>
          <Text style={styles.emptyIcon}>📊</Text>
          <Text style={styles.emptyText}>No recommendations yet</Text>
          <Text style={styles.emptySubtext}>Tap Run to start your first analysis</Text>
        </View>
      ) : (
        <FlatList
          data={top10}
          keyExtractor={(item) => item.ticker}
          renderItem={({ item, index }) => (
            <RecommendationCard rank={index + 1} prediction={item} />
          )}
          contentContainerStyle={styles.list}
          refreshControl={<RefreshControl refreshing={refreshing} onRefresh={onRefresh} tintColor="#0EA5E9" />}
          showsVerticalScrollIndicator={false}
        />
      )}
    </SafeAreaView>
  )
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: '#0F172A' },
  header: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center', paddingHorizontal: 16, paddingVertical: 12 },
  greeting: { fontSize: 17, fontWeight: '700', color: '#F1F5F9' },
  subheader: { fontSize: 12, color: '#94A3B8', marginTop: 2 },
  runBtn: { backgroundColor: '#0EA5E9', borderRadius: 8, paddingHorizontal: 16, paddingVertical: 8 },
  runBtnDisabled: { opacity: 0.6 },
  runBtnText: { color: '#fff', fontWeight: '600', fontSize: 13 },
  exchangeRow: { maxHeight: 44, marginBottom: 8 },
  exchip: { paddingHorizontal: 12, paddingVertical: 6, borderRadius: 6, borderWidth: 1, borderColor: '#334155' },
  exchipActive: { backgroundColor: '#0EA5E920', borderColor: '#0EA5E9' },
  exchipText: { fontSize: 12, fontWeight: '600', color: '#94A3B8' },
  exchipTextActive: { color: '#0EA5E9' },
  summaryCard: { marginHorizontal: 16, marginBottom: 8, backgroundColor: '#1E293B', borderRadius: 10, padding: 12, borderWidth: 1, borderColor: '#334155' },
  regime: { fontSize: 11, fontWeight: '700', color: '#0EA5E9', marginBottom: 4 },
  summary: { fontSize: 12, color: '#94A3B8', lineHeight: 18 },
  list: { paddingHorizontal: 16, paddingBottom: 20 },
  center: { flex: 1, justifyContent: 'center', alignItems: 'center', gap: 8 },
  emptyIcon: { fontSize: 48 },
  emptyText: { fontSize: 16, fontWeight: '600', color: '#F1F5F9' },
  emptySubtext: { fontSize: 13, color: '#94A3B8' },
})
