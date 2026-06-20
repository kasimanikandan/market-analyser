import { Text } from 'react-native'
import { Tabs } from 'expo-router'
import { useAuthStore } from '../../store/authStore'

export default function TabsLayout() {
  const { user } = useAuthStore()
  const isAdmin = user?.role === 'admin'

  return (
    <Tabs
      screenOptions={{
        headerShown: false,
        tabBarStyle: { backgroundColor: '#1E293B', borderTopColor: '#334155', height: 60 },
        tabBarActiveTintColor: '#0EA5E9',
        tabBarInactiveTintColor: '#64748B',
        tabBarLabelStyle: { fontSize: 11, marginBottom: 4 },
      }}
    >
      <Tabs.Screen name="index" options={{ title: 'Dashboard', tabBarIcon: ({ color }) => <TabIcon emoji="📊" color={color} /> }} />
      <Tabs.Screen name="history" options={{ title: 'History', tabBarIcon: ({ color }) => <TabIcon emoji="🕐" color={color} /> }} />
      <Tabs.Screen name="settings" options={{ title: 'Settings', tabBarIcon: ({ color }) => <TabIcon emoji="⚙️" color={color} /> }} />
      <Tabs.Screen name="admin" options={{ href: isAdmin ? '/(tabs)/admin' : null, title: 'Admin', tabBarIcon: ({ color }) => <TabIcon emoji="🛡️" color={color} /> }} />
    </Tabs>
  )
}

function TabIcon({ emoji, color }: { emoji: string; color: string }) {
  return <Text style={{ fontSize: 20, opacity: color === '#0EA5E9' ? 1 : 0.6 }}>{emoji}</Text>
}
