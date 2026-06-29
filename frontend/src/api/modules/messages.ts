import api from '../index'
import type { ApiResponse } from '../../types'

export interface PrivateMessage {
  id: number
  sender_id: number
  receiver_id: number
  content: string
  is_read?: boolean
  created_at?: string
}

export interface PrivateMessageThread {
  user: {
    user_id: number
    username?: string
    avatar?: string
  }
  messages: PrivateMessage[]
}

export interface PrivateConversation {
  user_id: number
  username?: string
  avatar?: string
  last_message?: string
  last_time?: string
  last_at?: string
  unread_count?: number
}

export function getPrivateConversations() {
  return api.get<ApiResponse<PrivateConversation[]>>('/messages/conversations')
}

export function getPrivateThread(userId: number | string) {
  return api.get<ApiResponse<PrivateMessageThread>>(`/messages/${userId}`)
}

export function sendPrivateMessage(userId: number | string, content: string) {
  return api.post<ApiResponse<PrivateMessage>>(`/messages/${userId}`, { content })
}
