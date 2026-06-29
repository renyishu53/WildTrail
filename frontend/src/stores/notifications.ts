import { defineStore } from 'pinia'
import { ref } from 'vue'
import type { Notification, NotificationListData } from '../types'
import { getToken } from '../utils'
import { getNotifications, markRead, markAllRead, getUnreadCount } from '../api/modules/notifications'

export const useNotificationStore = defineStore('notifications', () => {
  const list = ref<Notification[]>([])
  const unreadCount = ref<number>(0)
  const loading = ref<boolean>(false)

  async function fetchList(type: string = ''): Promise<void> {
    if (!getToken()) {
      list.value = []
      unreadCount.value = 0
      return
    }
    loading.value = true
    try {
      const res = await getNotifications({ type, page_size: 100 })
      const data = res.data?.data as NotificationListData | undefined
      list.value = data?.list || []
    } catch {
      list.value = []
    } finally {
      loading.value = false
    }
  }

  async function fetchUnreadCount(): Promise<void> {
    if (!getToken()) {
      unreadCount.value = 0
      return
    }
    try {
      const res = await getUnreadCount()
      unreadCount.value = res.data?.data?.count || 0
    } catch {
      unreadCount.value = 0
    }
  }

  async function readOne(id: number | string): Promise<void> {
    try {
      await markRead(id)
      const item = list.value.find((n: Notification) => n.id === id)
      if (item) item.is_read = true
      unreadCount.value = Math.max(0, unreadCount.value - 1)
    } catch {
      // silent
    }
  }

  async function readAll(): Promise<void> {
    try {
      await markAllRead()
      list.value.forEach((n: Notification) => { n.is_read = true })
      unreadCount.value = 0
    } catch {
      // silent
    }
  }

  return {
    list,
    unreadCount,
    loading,
    fetchList,
    fetchUnreadCount,
    readOne,
    readAll,
  }
})
