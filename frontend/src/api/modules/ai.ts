import api from '../index'
import { getToken } from '../../utils'

const BASE_URL = '/api'

export function chat(query: string, conversationId?: number | null): string {
  const token = getToken()
  const params = new URLSearchParams()
  params.append('query', query)
  if (conversationId) {
    params.append('conversation_id', String(conversationId))
  }
  if (token) {
    params.append('token', token)
  }
  return `${BASE_URL}/ai/chat?${params.toString()}`
}

export function getHistory() {
  return api.get('/ai/history')
}

export function getHistoryDetail(conversationId: number) {
  return api.get(`/ai/history/${conversationId}`)
}

export function deleteHistoryItem(conversationId: number) {
  return api.delete(`/ai/history/${conversationId}`)
}

export function clearHistory() {
  return api.delete('/ai/history')
}
