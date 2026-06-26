import api from '../index'
import type { ApiResponse, PaginatedData, QA, QAReply } from '../../types'

export function getQAList(params: Record<string, unknown>) {
  return api.get<ApiResponse<PaginatedData<QA>>>('/qa', { params })
}

export function getQADetail(id: number | string) {
  return api.get<ApiResponse<QA & { replies?: QAReply[] }>>(`/qa/${id}`)
}

export function createQA(data: Record<string, unknown>) {
  return api.post<ApiResponse<QA>>('/qa', data)
}

export function replyQA(id: number | string, content: string) {
  return api.post<ApiResponse<QAReply>>(`/qa/${id}/reply`, { content })
}

export function likeQA(id: number | string) {
  return api.post<ApiResponse<null>>(`/qa/${id}/like`)
}

export function getMyQA() {
  return api.get<ApiResponse<QA[]>>('/qa/my/list')
}
