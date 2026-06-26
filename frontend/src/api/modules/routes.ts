import api from '../index'
import type { ApiResponse, PaginatedData, Route } from '../../types'

export function getRoutes(params: Record<string, unknown>) {
  return api.get<ApiResponse<PaginatedData<Route>>>('/routes', { params })
}

export function getRouteDetail(id: number | string) {
  return api.get<ApiResponse<Route>>(`/routes/${id}`)
}

export function createRoute(data: Record<string, unknown>) {
  return api.post<ApiResponse<Route>>('/routes', data)
}

export function updateRoute(id: number | string, data: Record<string, unknown>) {
  return api.put<ApiResponse<Route>>(`/routes/${id}`, data)
}

export function likeRoute(id: number | string) {
  return api.post<ApiResponse<null>>(`/routes/${id}/like`)
}

export function commentRoute(id: number | string, content: string) {
  return api.post<ApiResponse<null>>(`/routes/${id}/comment`, { content })
}