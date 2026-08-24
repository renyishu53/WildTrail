import api from '../index'
import type { ApiResponse, PaginatedData, Route } from '../../types'

export function getRoutes(params: Record<string, unknown>) {
  return api.get<ApiResponse<PaginatedData<Route>>>('/routes', { params })
}

export function getRouteDetail(id: number | string) {
  return api.get<ApiResponse<Route>>(`/routes/${id}`)
}

export function replaceRouteWaypoints(id: number | string, waypoints: Array<Record<string, unknown>>) {
  return api.put<ApiResponse<{ route_id: number; count: number }>>(`/routes/${id}/waypoints`, waypoints)
}

export function getMyRoutes() {
  return api.get<ApiResponse<Route[]>>('/routes/my/list')
}

export function getMyRouteDetail(id: number | string) {
  return api.get<ApiResponse<Route>>(`/routes/my/${id}`)
}

export function createRoute(data: Record<string, unknown>) {
  return api.post<ApiResponse<Route>>('/routes', data)
}

export function updateRoute(id: number | string, data: Record<string, unknown>) {
  return api.put<ApiResponse<Route>>(`/routes/${id}`, data)
}

export function likeRoute(id: number | string) {
  return api.post<ApiResponse<{ likes: number; is_liked: boolean }>>(`/routes/${id}/like`)
}

export function commentRoute(id: number | string, content: string, parentId?: number | string) {
  return api.post<ApiResponse<null>>(`/routes/${id}/comment`, { content, parent_id: parentId })
}

export function replyRouteComment(routeId: number | string, commentId: number | string, content: string) {
  return api.post<ApiResponse<Record<string, unknown>>>(`/routes/${routeId}/comment/${commentId}/reply`, { content })
}

export function likeRouteComment(commentId: number | string) {
  return api.post<ApiResponse<{ likes: number; is_liked: boolean }>>(`/routes/comments/${commentId}/like`)
}

export function toggleRouteStatus(id: number | string, status: string) {
  return api.put<ApiResponse<null>>(`/routes/${id}/status`, null, { params: { status } })
}
