import { View, Text, StyleSheet, ActivityIndicator } from 'react-native'

export interface PipelineStep {
  name: string
  status: 'pending' | 'running' | 'complete' | 'failed'
}

const STATUS_ICONS: Record<string, string> = {
  pending: '⭕', running: '🔄', complete: '✅', failed: '❌',
}

export function PipelineProgress({ steps }: { steps: PipelineStep[] }) {
  const completed = steps.filter((s) => s.status === 'complete').length
  const progress = completed / steps.length

  return (
    <View style={styles.container}>
      <View style={styles.progressBar}>
        <View style={[styles.progressFill, { width: `${progress * 100}%` }]} />
      </View>
      <Text style={styles.progressText}>{completed}/{steps.length} steps</Text>
      <View style={styles.steps}>
        {steps.map((step) => (
          <View key={step.name} style={[styles.step, step.status === 'pending' && styles.stepPending]}>
            {step.status === 'running' ? (
              <ActivityIndicator size="small" color="#0EA5E9" />
            ) : (
              <Text style={styles.stepIcon}>{STATUS_ICONS[step.status]}</Text>
            )}
            <Text style={[styles.stepName, step.status === 'running' && styles.stepNameActive]}>
              {step.name}
            </Text>
          </View>
        ))}
      </View>
    </View>
  )
}

const styles = StyleSheet.create({
  container: { padding: 16 },
  progressBar: { height: 4, backgroundColor: '#334155', borderRadius: 2, marginBottom: 8 },
  progressFill: { height: 4, backgroundColor: '#0EA5E9', borderRadius: 2 },
  progressText: { fontSize: 12, color: '#94A3B8', marginBottom: 12, textAlign: 'right' },
  steps: { gap: 10 },
  step: { flexDirection: 'row', alignItems: 'center', gap: 10 },
  stepPending: { opacity: 0.4 },
  stepIcon: { fontSize: 16, width: 24, textAlign: 'center' },
  stepName: { fontSize: 13, color: '#F1F5F9' },
  stepNameActive: { color: '#0EA5E9', fontWeight: '600' },
})
