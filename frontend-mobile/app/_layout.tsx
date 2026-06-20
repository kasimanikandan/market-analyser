import { useEffect } from 'react'
import { Stack, router } from 'expo-router'
import { StatusBar } from 'expo-status-bar'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import * as Notifications from 'expo-notifications'
import { useAuthStore } from '../store/authStore'
import { usePushNotifications } from '../hooks/usePushNotifications'

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 5 * 60 * 1000,
      retry: 1,
    },
  },
})

function RootLayoutNav() {
  const { accessToken, loadFromStorage } = useAuthStore()
  usePushNotifications()

  useEffect(() => {
    loadFromStorage()
  }, [])

  useEffect(() => {
    if (accessToken === null) {
      // Not loaded yet, wait
    }
  }, [accessToken])

  useEffect(() => {
    const sub = Notifications.addNotificationResponseReceivedListener((response) => {
      const data = response.notification.request.content.data
      if (data?.run_id) {
        router.push(`/run/${data.run_id}`)
      }
    })
    return () => sub.remove()
  }, [])

  return (
    <Stack screenOptions={{ headerShown: false, contentStyle: { backgroundColor: '#0F172A' } }}>
      <Stack.Screen name="(auth)" />
      <Stack.Screen name="(tabs)" />
      <Stack.Screen name="run/[runId]" options={{ presentation: 'modal', headerShown: true, headerTitle: 'Run Details', headerStyle: { backgroundColor: '#0F172A' }, headerTintColor: '#F1F5F9' }} />
    </Stack>
  )
}

export default function RootLayout() {
  return (
    <QueryClientProvider client={queryClient}>
      <StatusBar style="light" backgroundColor="#0F172A" />
      <RootLayoutNav />
    </QueryClientProvider>
  )
}
