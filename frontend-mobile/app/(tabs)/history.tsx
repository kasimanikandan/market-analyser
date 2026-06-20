import { useState } from 'react'
import { View, Text, StyleSheet, FlatList, TouchableOpacity, ActivityIndicator, RefreshControl } from 'react-native'
import { SafeAreaView } from 'react-native-safe-area-context'
import { router } from 'expo-router'
import { format } from 'date-fns'
import { useAnalysisHistory } from '../../hooks/useRecommendations'

const STATUS_COLORS: Record<string, string> = {
  completed: '#22C55E',
  failed: '#EF4444',
  running: '#0EA5E9',
  pending: '#94A3B8',
}

const STATUS_ICONS: Record<string, string> = {
  completed: '✅',
  failed: '❌',
  running: '⏳',
  pending: '🕐',
}

export default function HistoryScreen() {
  const [page, setPage] = useState(1)
  const { data, isLoading, refetch } = useAnalysisHistory(page)
  const [refreshing, setRefreshing] = useState(false)

  const onRefresh = async () => {
    setRefreshing(true)
    await refetch()
    setRefreshing(false)
  }

  return (
    <SafeAreaView style={styles.root} edges={['top']}>
      <View style={styles.header}>
        <Text style={styles.title}>Analysis History</Text>
        <Text style={styles.subtitle}>{data?.total ?? 0} total runs</Text>
      </View>

      {isLoading ? (
        <View style={styles.center}><ActivityIndicator size="large" color="#0EA5E9" /></View>
      ) : (
        <FlatList
          data={data?.items ?? []}
          keyExtractor={(item) => item.run_id}
          contentContainerStyle={styles.list}
          refreshControl={<RefreshControl refreshing={refreshing} onRefresh={onRefresh} tintColor="#0EA5E9" />}
          renderItem={({ item }) => (
            <TouchableOpacity style={styles.card} activeOpacity={0.7} onPress={() => router.push(`/run/${item.run_id}`)}>
              <View style={styles.cardRow}>
                <Text style={styles.statusIcon}>{STATUS_ICONS[item.status]}</Text>
                <View style={styles.cardBody}>
                  <View style={styles.cardTop}>
                    <Text style={styles.exchange}>{item.exchange}</Text>
                    <View style={[styles.badge, { backgroundColor: STATUS_COLORS[item.status] + '20', borderColor: STATUS_COLORS[item.status] }]}>
                      <Text style={[styles.badgeText, { color: STATUS_COLORS[item.status] }]}>{item.status}</Text>
                    </View>
                  </View>
                  <Text style={styles.cardDate}>
                    {format(new Date(item.created_at), 'MMM d, yyyy — h:mm a')}
                    {item.result?.duration_seconds ? ` · ${item.result.duration_seconds.toFixed(1)}s` : ''}
                  </Text>
                  {item.result?.top_10?.length ? (
                    <Text style={styles.cardMeta}>{item.result.top_10.length} recommendations</Text>
                  ) : null}
                </View>
                <Text style={styles.chevron}>›</Text>
              </View>
            </TouchableOpacity>
          )}
          ListEmptyComponent={() => (
            <View style={styles.center}>
              <Text style={styles.emptyText}>No analysis runs yet</Text>
            </View>
          )}
          ListFooterComponent={() =>
            data && data.total > 20 ? (
              <View style={styles.pagination}>
                <TouchableOpacity style={[styles.pageBtn, page <= 1 && styles.pageBtnDisabled]} disabled={page <= 1} onPress={() => setPage((p) => p - 1)}>
                  <Text style={styles.pageBtnText}>← Prev</Text>
                </TouchableOpacity>
                <Text style={styles.pageNum}>Page {page}</Text>
                <TouchableOpacity style={[styles.pageBtn, page * 20 >= data.total && styles.pageBtnDisabled]} disabled={page * 20 >= data.total} onPress={() => setPage((p) => p + 1)}>
                  <Text style={styles.pageBtnText}>Next →</Text>
                </TouchableOpacity>
              </View>
            ) : null
          }
        />
      )}
    </SafeAreaView>
  )
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: '#0F172A' },
  header: { paddingHorizontal: 16, paddingVertical: 12 },
  title: { fontSize: 22, fontWeight: '700', color: '#F1F5F9' },
  subtitle: { fontSize: 13, color: '#94A3B8', marginTop: 2 },
  center: { flex: 1, justifyContent: 'center', alignItems: 'center', paddingTop: 60 },
  list: { padding: 16, gap: 10 },
  card: { backgroundColor: '#1E293B', borderRadius: 10, padding: 14, borderWidth: 1, borderColor: '#334155' },
  cardRow: { flexDirection: 'row', alignItems: 'flex-start', gap: 12 },
  statusIcon: { fontSize: 20, marginTop: 2 },
  cardBody: { flex: 1 },
  cardTop: { flexDirection: 'row', alignItems: 'center', gap: 8, marginBottom: 4 },
  exchange: { fontSize: 15, fontWeight: '700', color: '#F1F5F9' },
  badge: { borderRadius: 4, borderWidth: 1, paddingHorizontal: 6, paddingVertical: 2 },
  badgeText: { fontSize: 11, fontWeight: '600' },
  cardDate: { fontSize: 12, color: '#94A3B8' },
  cardMeta: { fontSize: 12, color: '#64748B', marginTop: 2 },
  pagination: { flexDirection: 'row', justifyContent: 'center', alignItems: 'center', gap: 16, paddingVertical: 16 },
  pageBtn: { backgroundColor: '#1E293B', borderRadius: 8, paddingHorizontal: 16, paddingVertical: 8, borderWidth: 1, borderColor: '#334155' },
  pageBtnDisabled: { opacity: 0.4 },
  pageBtnText: { color: '#F1F5F9', fontSize: 13 },
  pageNum: { color: '#94A3B8', fontSize: 13 },
  emptyText: { color: '#94A3B8', fontSize: 15 },
  chevron: { fontSize: 22, color: '#475569', alignSelf: 'center' },
})
