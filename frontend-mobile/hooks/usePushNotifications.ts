import { useEffect, useRef } from 'react'
import * as Notifications from 'expo-notifications'
import * as Device from 'expo-device'
import { Platform } from 'react-native'
import { apiClient } from '../lib/apiClient'
import { useAuthStore } from '../store/authStore'

Notifications.setNotificationHandler({
  handleNotification: async () => ({
    shouldShowAlert: true,
    shouldPlaySound: true,
    shouldSetBadge: true,
  }),
})

export function usePushNotifications() {
  const { user } = useAuthStore()
  const notificationListener = useRef<Notifications.EventSubscription>()
  const responseListener = useRef<Notifications.EventSubscription>()

  useEffect(() => {
    if (!user) return
    registerForPushNotifications()

    notificationListener.current = Notifications.addNotificationReceivedListener((_notification) => {
      // Notification received in foreground
    })
    responseListener.current = Notifications.addNotificationResponseReceivedListener((_response) => {
      // User tapped a notification — deep link handled in _layout.tsx
    })
    return () => {
      notificationListener.current?.remove()
      responseListener.current?.remove()
    }
  }, [user])

  async function registerForPushNotifications() {
    if (!Device.isDevice) return
    const { status: existingStatus } = await Notifications.getPermissionsAsync()
    let finalStatus = existingStatus
    if (existingStatus !== 'granted') {
      const { status } = await Notifications.requestPermissionsAsync()
      finalStatus = status
    }
    if (finalStatus !== 'granted') return

    if (Platform.OS === 'android') {
      await Notifications.setNotificationChannelAsync('default', {
        name: 'default',
        importance: Notifications.AndroidImportance.MAX,
        vibrationPattern: [0, 250, 250, 250],
      })
    }

    try {
      const token = await Notifications.getDevicePushTokenAsync()
      await apiClient.notifications.registerDeviceToken({
        fcm_token: token.data,
        device_name: Device.deviceName ?? 'Unknown',
        platform: Platform.OS,
      })
    } catch (_e) {
      // Fail silently — push is optional
    }
  }
}
