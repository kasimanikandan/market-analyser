import { useState } from 'react'
import { View, Text, StyleSheet, FlatList, TouchableOpacity, ActivityIndicator, Alert, RefreshControl } from 'react-native'
import { SafeAreaView } from 'react-native-safe-area-context'
import { useAdminUsers, useUpdateUserRole, useUpdateUserStatus } from '../../hooks/useAdmin'
import { useAuthStore } from '../../store/authStore'
import { UserAdminItem, UserRole } from '../../types/api'
import { format } from 'date-fns'

function UserCard({ item, isSelf }: { item: UserAdminItem; isSelf: boolean }) {
  const { mutate: updateRole, isPending: roleLoading } = useUpdateUserRole()
  const { mutate: updateStatus, isPending: statusLoading } = useUpdateUserStatus()
  const isLoading = roleLoading || statusLoading

  const handleRoleToggle = () => {
    const newRole: UserRole = item.role === 'admin' ? 'user' : 'admin'
    Alert.alert(
      'Change Role',
      `${item.role === 'admin' ? 'Demote' : 'Promote'} ${item.email} to ${newRole}?`,
      [
        { text: 'Cancel', style: 'cancel' },
        { text: 'Confirm', onPress: () => updateRole({ userId: item.user_id, role: newRole }) },
      ]
    )
  }

  const handleStatusToggle = () => {
    Alert.alert(
      item.is_active ? 'Deactivate User' : 'Activate User',
      `${item.is_active ? 'Deactivate' : 'Activate'} ${item.email}?`,
      [
        { text: 'Cancel', style: 'cancel' },
        { text: 'Confirm', style: item.is_active ? 'destructive' : 'default', onPress: () => updateStatus({ userId: item.user_id, is_active: !item.is_active }) },
      ]
    )
  }

  return (
    <View style={styles.card}>
      <View style={styles.cardHeader}>
        <View style={styles.avatar}>
          <Text style={styles.avatarText}>{item.email[0].toUpperCase()}</Text>
        </View>
        <View style={styles.cardInfo}>
          <View style={styles.cardNameRow}>
            <Text style={styles.cardName}>{item.full_name ?? '—'}</Text>
            {isSelf && <Text style={styles.selfLabel}>(you)</Text>}
          </View>
          <Text style={styles.cardEmail}>{item.email}</Text>
          <Text style={styles.cardMeta}>
            Joined: {item.created_at ? format(new Date(item.created_at), 'MMM d, yyyy') : '—'}
            {item.last_login_at ? ` · Last: ${format(new Date(item.last_login_at), 'MMM d')}` : ''}
          </Text>
        </View>
      </View>

      <View style={styles.badgeRow}>
        <View style={[styles.badge, item.role === 'admin' ? styles.badgeAdmin : styles.badgeUser]}>
          <Text style={[styles.badgeText, item.role === 'admin' ? styles.badgeAdminText : styles.badgeUserText]}>
            {item.role === 'admin' ? '🛡️ Admin' : '👤 User'}
          </Text>
        </View>
        <View style={[styles.badge, item.is_active ? styles.badgeActive : styles.badgeInactive]}>
          <Text style={[styles.badgeText, item.is_active ? styles.badgeActiveText : styles.badgeInactiveText]}>
            {item.is_active ? '✅ Active' : '❌ Inactive'}
          </Text>
        </View>
        <View style={[styles.badge, item.email_verified ? styles.badgeActive : styles.badgeUser]}>
          <Text style={[styles.badgeText, item.email_verified ? styles.badgeActiveText : styles.badgeUserText]}>
            {item.email_verified ? '✉️ Verified' : '✉️ Unverified'}
          </Text>
        </View>
      </View>

      {!isSelf && (
        <View style={styles.actionRow}>
          <TouchableOpacity
            style={[styles.actionBtn, isLoading && styles.actionBtnDisabled]}
            onPress={handleRoleToggle}
            disabled={isLoading}
          >
            <Text style={styles.actionBtnText}>{item.role === 'admin' ? 'Demote' : 'Promote'}</Text>
          </TouchableOpacity>
          <TouchableOpacity
            style={[
              styles.actionBtn,
              item.is_active ? styles.actionBtnDestructive : styles.actionBtnSuccess,
              isLoading && styles.actionBtnDisabled,
            ]}
            onPress={handleStatusToggle}
            disabled={isLoading}
          >
            <Text style={[styles.actionBtnText, item.is_active ? styles.actionBtnDestructiveText : styles.actionBtnSuccessText]}>
              {item.is_active ? 'Deactivate' : 'Activate'}
            </Text>
          </TouchableOpacity>
        </View>
      )}
    </View>
  )
}

export default function AdminScreen() {
  const { user } = useAuthStore()
  const [page, setPage] = useState(1)
  const [refreshing, setRefreshing] = useState(false)
  const { data, isLoading, refetch } = useAdminUsers(page)

  if (user?.role !== 'admin') {
    return (
      <SafeAreaView style={styles.root} edges={['top']}>
        <View style={styles.center}>
          <Text style={styles.forbiddenIcon}>🚫</Text>
          <Text style={styles.forbiddenText}>Admin access only</Text>
        </View>
      </SafeAreaView>
    )
  }

  const onRefresh = async () => {
    setRefreshing(true)
    await refetch()
    setRefreshing(false)
  }

  return (
    <SafeAreaView style={styles.root} edges={['top']}>
      <View style={styles.header}>
        <Text style={styles.title}>User Management</Text>
        <Text style={styles.subtitle}>{data?.total ?? 0} total users</Text>
      </View>

      {isLoading ? (
        <View style={styles.center}><ActivityIndicator size="large" color="#0EA5E9" /></View>
      ) : (
        <FlatList
          data={data?.items ?? []}
          keyExtractor={(item) => item.user_id}
          contentContainerStyle={styles.list}
          refreshControl={<RefreshControl refreshing={refreshing} onRefresh={onRefresh} tintColor="#0EA5E9" />}
          renderItem={({ item }) => <UserCard item={item} isSelf={item.user_id === user?.user_id} />}
          ListEmptyComponent={() => (
            <View style={styles.center}><Text style={styles.emptyText}>No users found</Text></View>
          )}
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
  list: { padding: 16, gap: 12 },
  card: { backgroundColor: '#1E293B', borderRadius: 12, padding: 14, borderWidth: 1, borderColor: '#334155' },
  cardHeader: { flexDirection: 'row', gap: 12, marginBottom: 10 },
  avatar: { width: 40, height: 40, borderRadius: 20, backgroundColor: '#0EA5E920', justifyContent: 'center', alignItems: 'center' },
  avatarText: { fontSize: 16, fontWeight: '700', color: '#0EA5E9' },
  cardInfo: { flex: 1 },
  cardNameRow: { flexDirection: 'row', alignItems: 'center', gap: 6 },
  cardName: { fontSize: 14, fontWeight: '700', color: '#F1F5F9' },
  selfLabel: { fontSize: 11, color: '#0EA5E9' },
  cardEmail: { fontSize: 12, color: '#94A3B8', marginTop: 2, fontFamily: 'monospace' },
  cardMeta: { fontSize: 11, color: '#64748B', marginTop: 2 },
  badgeRow: { flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginBottom: 10 },
  badge: { paddingHorizontal: 8, paddingVertical: 3, borderRadius: 4, borderWidth: 1 },
  badgeText: { fontSize: 11, fontWeight: '600' },
  badgeAdmin: { backgroundColor: '#0EA5E920', borderColor: '#0EA5E9' },
  badgeAdminText: { color: '#0EA5E9' },
  badgeUser: { backgroundColor: '#33415520', borderColor: '#334155' },
  badgeUserText: { color: '#64748B' },
  badgeActive: { backgroundColor: '#22C55E20', borderColor: '#22C55E' },
  badgeActiveText: { color: '#22C55E' },
  badgeInactive: { backgroundColor: '#EF444420', borderColor: '#EF4444' },
  badgeInactiveText: { color: '#EF4444' },
  actionRow: { flexDirection: 'row', gap: 8 },
  actionBtn: { flex: 1, paddingVertical: 8, borderRadius: 8, borderWidth: 1, borderColor: '#334155', alignItems: 'center' },
  actionBtnDisabled: { opacity: 0.5 },
  actionBtnText: { fontSize: 13, fontWeight: '600', color: '#94A3B8' },
  actionBtnDestructive: { borderColor: '#EF444460', backgroundColor: '#EF444410' },
  actionBtnDestructiveText: { color: '#EF4444' },
  actionBtnSuccess: { borderColor: '#22C55E60', backgroundColor: '#22C55E10' },
  actionBtnSuccessText: { color: '#22C55E' },
  forbiddenIcon: { fontSize: 48 },
  forbiddenText: { fontSize: 16, color: '#94A3B8', marginTop: 8 },
  emptyText: { color: '#94A3B8', fontSize: 15 },
})
