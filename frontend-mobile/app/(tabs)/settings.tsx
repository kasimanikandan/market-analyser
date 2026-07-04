import { useEffect, useState } from 'react'
import { View, Text, StyleSheet, ScrollView, Switch, TouchableOpacity, ActivityIndicator, Alert, TextInput } from 'react-native'
import { SafeAreaView } from 'react-native-safe-area-context'
import { useSettings, useUpdateSettings } from '../../hooks/useSettings'
import { useAuthStore } from '../../store/authStore'
import { useLogout } from '../../hooks/useAuth'
import { SUPPORTED_EXCHANGES, LLM_PROVIDERS, LLMProviderName } from '../../types/api'

export default function SettingsScreen() {
  const { user } = useAuthStore()
  const { data: settings, isLoading } = useSettings()
  const { mutate: updateSettings, isPending } = useUpdateSettings()
  const { mutate: logout } = useLogout()

  const [markets, setMarkets] = useState<string[]>([])
  const [notifyEmail, setNotifyEmail] = useState(true)
  const [notifyPush, setNotifyPush] = useState(true)
  const [notifySms, setNotifySms] = useState(false)
  const [phoneNumber, setPhoneNumber] = useState('')
  const [scheduleEnabled, setScheduleEnabled] = useState(true)
  const [riskTolerance, setRiskTolerance] = useState<'Conservative' | 'Moderate' | 'Aggressive'>('Moderate')
  const [llmProvider, setLlmProvider] = useState<LLMProviderName>('anthropic')
  const [llmModel, setLlmModel] = useState('claude-opus-4-8')
  const [llmApiKey, setLlmApiKey] = useState('')
  const [showApiKey, setShowApiKey] = useState(false)

  useEffect(() => {
    if (settings) {
      setMarkets(settings.markets ?? ['NSE'])
      setNotifyEmail(settings.notify_email)
      setNotifyPush(settings.notify_mobile_push)
      setNotifySms(settings.notify_sms ?? false)
      setPhoneNumber(settings.phone_number ?? '')
      setScheduleEnabled(settings.schedule_enabled)
      setRiskTolerance(settings.risk_tolerance)
      setLlmProvider(settings.llm_provider ?? 'anthropic')
      setLlmModel(settings.llm_model ?? 'claude-opus-4-8')
    }
  }, [settings])

  // Auto-select first model when provider changes.
  const handleProviderChange = (provider: LLMProviderName) => {
    setLlmProvider(provider)
    const firstModel = LLM_PROVIDERS[provider]?.models[0]?.id ?? ''
    setLlmModel(firstModel)
  }

  const toggleMarket = (ex: string) => {
    setMarkets((prev) => prev.includes(ex) ? prev.filter((m) => m !== ex) : [...prev, ex])
  }

  const save = () => {
    updateSettings({
      markets,
      notify_email: notifyEmail,
      notify_mobile_push: notifyPush,
      notify_sms: notifySms,
      phone_number: phoneNumber.trim() || null,
      schedule_enabled: scheduleEnabled,
      risk_tolerance: riskTolerance,
      llm_provider: llmProvider,
      llm_model: llmModel,
      ...(llmApiKey !== '' ? { llm_api_key: llmApiKey } : {}),
    } as any)
  }

  const confirmLogout = () => {
    Alert.alert('Sign out', 'Are you sure you want to sign out?', [
      { text: 'Cancel', style: 'cancel' },
      { text: 'Sign out', style: 'destructive', onPress: () => logout() },
    ])
  }

  const confirmClearApiKey = () => {
    Alert.alert('Clear API Key', 'Remove your saved API key?', [
      { text: 'Cancel', style: 'cancel' },
      { text: 'Clear', style: 'destructive', onPress: () => { setLlmApiKey(''); updateSettings({ llm_api_key: '' } as any) } },
    ])
  }

  if (isLoading) {
    return <View style={styles.center}><ActivityIndicator size="large" color="#0EA5E9" /></View>
  }

  const currentProviderModels = LLM_PROVIDERS[llmProvider]?.models ?? []

  return (
    <SafeAreaView style={styles.root} edges={['top']}>
      <ScrollView contentContainerStyle={styles.container}>
        {/* User header */}
        <View style={styles.userCard}>
          <View style={styles.avatar}>
            <Text style={styles.avatarText}>{user?.full_name?.[0] ?? user?.email?.[0]?.toUpperCase() ?? 'U'}</Text>
          </View>
          <View>
            <Text style={styles.userName}>{user?.full_name ?? 'User'}</Text>
            <Text style={styles.userEmail}>{user?.email}</Text>
            <View style={[styles.roleBadge, user?.role === 'admin' && styles.roleBadgeAdmin]}>
              <Text style={[styles.roleText, user?.role === 'admin' && styles.roleTextAdmin]}>
                {user?.role === 'admin' ? '🛡️ Admin' : '👤 User'}
              </Text>
            </View>
          </View>
        </View>

        {/* AI Provider */}
        <View style={styles.section}>
          <Text style={styles.sectionTitle}>AI Model Provider</Text>
          <Text style={styles.sectionSubtitle}>Choose which AI powers your analysis</Text>

          {/* Provider chips */}
          <View style={styles.chipGrid}>
            {(Object.keys(LLM_PROVIDERS) as LLMProviderName[]).map((key) => (
              <TouchableOpacity
                key={key}
                style={[styles.chip, llmProvider === key && styles.chipActive]}
                onPress={() => handleProviderChange(key)}
              >
                <Text style={[styles.chipText, llmProvider === key && styles.chipTextActive]}>
                  {LLM_PROVIDERS[key].name}
                </Text>
              </TouchableOpacity>
            ))}
          </View>

          {/* Model selector */}
          <Text style={[styles.sectionTitle, { fontSize: 12, marginTop: 12, marginBottom: 6 }]}>Model</Text>
          <View style={styles.modelList}>
            {currentProviderModels.map((m) => (
              <TouchableOpacity
                key={m.id}
                style={[styles.modelRow, llmModel === m.id && styles.modelRowActive]}
                onPress={() => setLlmModel(m.id)}
              >
                <View style={[styles.radio, llmModel === m.id && styles.radioActive]}>
                  {llmModel === m.id && <View style={styles.radioDot} />}
                </View>
                <Text style={[styles.modelText, llmModel === m.id && styles.modelTextActive]}>{m.name}</Text>
              </TouchableOpacity>
            ))}
          </View>

          {/* API key */}
          <Text style={[styles.sectionTitle, { fontSize: 12, marginTop: 12, marginBottom: 4 }]}>
            Your API Key <Text style={styles.optionalLabel}>(optional)</Text>
          </Text>
          {settings?.llm_api_key_set && (
            <View style={styles.keySetRow}>
              <Text style={styles.keySetText}>✅ Custom key saved</Text>
              <TouchableOpacity onPress={confirmClearApiKey}>
                <Text style={styles.clearKeyText}>Clear</Text>
              </TouchableOpacity>
            </View>
          )}
          <View style={styles.keyRow}>
            <TextInput
              style={styles.keyInput}
              placeholder={settings?.llm_api_key_set ? '••••••  (enter new to replace)' : 'sk-… (leave blank for platform key)'}
              placeholderTextColor="#64748B"
              secureTextEntry={!showApiKey}
              value={llmApiKey}
              onChangeText={setLlmApiKey}
              autoCapitalize="none"
              autoCorrect={false}
            />
            <TouchableOpacity style={styles.eyeBtn} onPress={() => setShowApiKey((s) => !s)}>
              <Text>{showApiKey ? '🙈' : '👁️'}</Text>
            </TouchableOpacity>
          </View>
          <Text style={styles.keyHint}>Stored AES-256 encrypted at rest.</Text>
        </View>

        {/* Schedule */}
        <View style={styles.section}>
          <Text style={styles.sectionTitle}>Analysis Schedule</Text>
          <View style={styles.row}>
            <Text style={styles.rowLabel}>Auto-run daily</Text>
            <Switch value={scheduleEnabled} onValueChange={setScheduleEnabled} trackColor={{ true: '#0EA5E9' }} />
          </View>
        </View>

        {/* Markets */}
        <View style={styles.section}>
          <Text style={styles.sectionTitle}>Markets to Analyze</Text>
          <View style={styles.chipGrid}>
            {SUPPORTED_EXCHANGES.map((ex) => (
              <TouchableOpacity
                key={ex}
                style={[styles.chip, markets.includes(ex) && styles.chipActive]}
                onPress={() => toggleMarket(ex)}
              >
                <Text style={[styles.chipText, markets.includes(ex) && styles.chipTextActive]}>{ex}</Text>
              </TouchableOpacity>
            ))}
          </View>
        </View>

        {/* Risk */}
        <View style={styles.section}>
          <Text style={styles.sectionTitle}>Risk Tolerance</Text>
          <View style={styles.riskRow}>
            {(['Conservative', 'Moderate', 'Aggressive'] as const).map((level) => (
              <TouchableOpacity
                key={level}
                style={[styles.riskBtn, riskTolerance === level && riskBtnActiveStyle(level)]}
                onPress={() => setRiskTolerance(level)}
              >
                <Text style={[styles.riskText, riskTolerance === level && riskTextActiveStyle(level)]}>{level}</Text>
              </TouchableOpacity>
            ))}
          </View>
        </View>

        {/* Notifications */}
        <View style={styles.section}>
          <Text style={styles.sectionTitle}>Notifications</Text>
          <View style={styles.row}>
            <Text style={styles.rowLabel}>Email</Text>
            <Switch value={notifyEmail} onValueChange={setNotifyEmail} trackColor={{ true: '#0EA5E9' }} />
          </View>
          <View style={styles.row}>
            <Text style={styles.rowLabel}>Push notifications</Text>
            <Switch value={notifyPush} onValueChange={setNotifyPush} trackColor={{ true: '#0EA5E9' }} />
          </View>
          <View style={styles.row}>
            <Text style={styles.rowLabel}>SMS</Text>
            <Switch value={notifySms} onValueChange={setNotifySms} trackColor={{ true: '#0EA5E9' }} />
          </View>
          {notifySms && (
            <View style={{ marginTop: 8 }}>
              <Text style={[styles.rowLabel, { marginBottom: 4 }]}>Phone number</Text>
              <TextInput
                style={styles.keyInput}
                placeholder="+14155552671"
                placeholderTextColor="#64748B"
                value={phoneNumber}
                onChangeText={setPhoneNumber}
                keyboardType="phone-pad"
                autoCapitalize="none"
                autoCorrect={false}
              />
              <Text style={styles.keyHint}>E.164 format — include country code, e.g. +91 for India.</Text>
            </View>
          )}
        </View>

        {/* Save */}
        <TouchableOpacity style={[styles.saveBtn, isPending && styles.saveBtnDisabled]} onPress={save} disabled={isPending}>
          {isPending ? <ActivityIndicator color="#fff" /> : <Text style={styles.saveBtnText}>Save Settings</Text>}
        </TouchableOpacity>

        {/* Sign out */}
        <TouchableOpacity style={styles.logoutBtn} onPress={confirmLogout}>
          <Text style={styles.logoutText}>Sign out</Text>
        </TouchableOpacity>
      </ScrollView>
    </SafeAreaView>
  )
}

const RISK_COLORS: Record<string, string> = {
  Conservative: '#22C55E',
  Moderate: '#F59E0B',
  Aggressive: '#EF4444',
}

function riskBtnActiveStyle(level: string) {
  const color = RISK_COLORS[level] ?? '#94A3B8'
  return { backgroundColor: color + '20', borderColor: color }
}

function riskTextActiveStyle(level: string) {
  return { color: RISK_COLORS[level] ?? '#94A3B8' }
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: '#0F172A' },
  center: { flex: 1, justifyContent: 'center', alignItems: 'center' },
  container: { padding: 16, gap: 16 },
  userCard: { flexDirection: 'row', alignItems: 'center', gap: 14, backgroundColor: '#1E293B', borderRadius: 12, padding: 16, borderWidth: 1, borderColor: '#334155' },
  avatar: { width: 48, height: 48, borderRadius: 24, backgroundColor: '#0EA5E920', justifyContent: 'center', alignItems: 'center' },
  avatarText: { fontSize: 20, fontWeight: '700', color: '#0EA5E9' },
  userName: { fontSize: 16, fontWeight: '700', color: '#F1F5F9' },
  userEmail: { fontSize: 13, color: '#94A3B8', marginTop: 2 },
  roleBadge: { marginTop: 4, alignSelf: 'flex-start', backgroundColor: '#33415520', borderRadius: 4, paddingHorizontal: 6, paddingVertical: 2 },
  roleBadgeAdmin: { backgroundColor: '#0EA5E920' },
  roleText: { fontSize: 11, fontWeight: '600', color: '#94A3B8' },
  roleTextAdmin: { color: '#0EA5E9' },
  section: { backgroundColor: '#1E293B', borderRadius: 12, padding: 16, borderWidth: 1, borderColor: '#334155' },
  sectionTitle: { fontSize: 14, fontWeight: '700', color: '#F1F5F9', marginBottom: 12 },
  sectionSubtitle: { fontSize: 12, color: '#94A3B8', marginTop: -8, marginBottom: 12 },
  row: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center', paddingVertical: 6 },
  rowLabel: { fontSize: 14, color: '#94A3B8' },
  chipGrid: { flexDirection: 'row', flexWrap: 'wrap', gap: 8 },
  chip: { paddingHorizontal: 10, paddingVertical: 6, borderRadius: 6, borderWidth: 1, borderColor: '#334155' },
  chipActive: { backgroundColor: '#0EA5E920', borderColor: '#0EA5E9' },
  chipText: { fontSize: 12, fontWeight: '600', color: '#94A3B8' },
  chipTextActive: { color: '#0EA5E9' },
  modelList: { gap: 6 },
  modelRow: { flexDirection: 'row', alignItems: 'center', gap: 10, paddingVertical: 8, paddingHorizontal: 12, borderRadius: 8, borderWidth: 1, borderColor: '#334155' },
  modelRowActive: { backgroundColor: '#0EA5E910', borderColor: '#0EA5E9' },
  radio: { width: 16, height: 16, borderRadius: 8, borderWidth: 2, borderColor: '#334155', justifyContent: 'center', alignItems: 'center' },
  radioActive: { borderColor: '#0EA5E9' },
  radioDot: { width: 8, height: 8, borderRadius: 4, backgroundColor: '#0EA5E9' },
  modelText: { fontSize: 13, color: '#94A3B8' },
  modelTextActive: { color: '#F1F5F9', fontWeight: '600' },
  optionalLabel: { fontWeight: '400', color: '#64748B' },
  keySetRow: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center', marginBottom: 8 },
  keySetText: { fontSize: 12, color: '#22C55E' },
  clearKeyText: { fontSize: 12, color: '#EF4444' },
  keyRow: { flexDirection: 'row', alignItems: 'center', backgroundColor: '#0F172A', borderRadius: 8, borderWidth: 1, borderColor: '#334155', paddingHorizontal: 12 },
  keyInput: { flex: 1, color: '#F1F5F9', fontSize: 14, paddingVertical: 10 },
  eyeBtn: { paddingLeft: 8 },
  keyHint: { fontSize: 11, color: '#64748B', marginTop: 4 },
  riskRow: { flexDirection: 'row', gap: 8 },
  riskBtn: { flex: 1, paddingVertical: 8, borderRadius: 8, borderWidth: 1, borderColor: '#334155', alignItems: 'center' },
  riskText: { fontSize: 12, fontWeight: '600', color: '#94A3B8' },
  saveBtn: { backgroundColor: '#0EA5E9', borderRadius: 10, padding: 14, alignItems: 'center' },
  saveBtnDisabled: { opacity: 0.6 },
  saveBtnText: { color: '#fff', fontSize: 15, fontWeight: '600' },
  logoutBtn: { paddingVertical: 14, alignItems: 'center', borderRadius: 10, borderWidth: 1, borderColor: '#EF444440' },
  logoutText: { color: '#EF4444', fontSize: 15, fontWeight: '600' },
})
