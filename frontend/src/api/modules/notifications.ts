import api from '../index'
import type { ApiResponse, NotificationListData, UnreadCountData } from '../../types'

export function getNotifications(params: {
  type?: string
  page?: number
  page_size?: number
}) {
  return api.get<ApiResponse<NotificationListData>>('/notifications', { params })
}

export function markRead(id: number | string) {
  return api.put<ApiResponse<null>>(`/notifications/${id}/read`)
}

export function markAllRead() {
  return api.put<ApiResponse<null>>('/notifications/read-all')
}

export function getUnreadCount() {
  return api.get<ApiResponse<UnreadCountData>>('/notifications/unread-count')
}