import api from '../index'
import type { ApiResponse, PaginatedData, Buddy, ApplicantAction } from '../../types'

export function getBuddies(params: Record<string, unknown>) {
  return api.get<ApiResponse<PaginatedData<Buddy>>>('/buddy', { params })
}

export function getBuddyDetail(id: number | string) {
  return api.get<ApiResponse<Buddy>>(`/buddy/${id}`)
}

export function createBuddy(data: Record<string, unknown>) {
  return api.post<ApiResponse<Buddy>>('/buddy', data)
}

export function applyBuddy(id: number | string, data: { experience: string; equipment: string; phone: string }) {
  return api.post<ApiResponse<null>>(`/buddy/${id}/apply`, data)
}

export function getApplicants(id: number | string) {
  return api.get<ApiResponse<Array<Record<string, unknown>>>>(`/buddy/${id}/applicants`)
}

export function likeBuddy(id: number | string) {
  return api.post<ApiResponse<{ likes: number; is_liked: boolean }>>(`/buddy/${id}/like`)
}

export function commentBuddy(id: number | string, content: string) {
  return api.post<ApiResponse<Record<string, unknown>>>(`/buddy/${id}/comment`, { content })
}

export function replyCommentBuddy(buddyId: number | string, commentId: number | string, content: string) {
  return api.post<ApiResponse<Record<string, unknown>>>(`/buddy/${buddyId}/comment/${commentId}/reply`, { content })
}

export function reviewApplicant(id: number | string, userId: number | string, action: ApplicantAction) {
  return api.put<ApiResponse<null>>(`/buddy/${id}/applicants/${userId}`, null, { params: { action } })
}

export function getMyBuddies() {
  return api.get<ApiResponse<{ posts: Buddy[]; applications: Array<Record<string, unknown>> }>>('/buddy/my/list')
}

export function updateBuddy(id: number | string, data: Record<string, unknown>) {
  return api.put<ApiResponse<Buddy>>(`/buddy/${id}`, data)
}

export function deleteBuddy(id: number | string) {
  return api.delete<ApiResponse<null>>(`/buddy/${id}`)
}
