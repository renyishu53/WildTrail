import api from '../index'
import type { ApiResponse, DashboardData, PaginatedData, UserInfo, Order, ReviewAction } from '../../types'

export function getDashboard() {
  return api.get<ApiResponse<DashboardData>>('/admin/dashboard')
}

export function getPendingRoutes() {
  return api.get<ApiResponse<PaginatedData<Record<string, unknown>>>>('/admin/pending/routes')
}

export function reviewRoute(id: number | string, action: ReviewAction, reason = '') {
  return api.put<ApiResponse<null>>(`/admin/review/route/${id}`, null, { params: { action, reason } })
}

export function getPendingSecondhand() {
  return api.get<ApiResponse<PaginatedData<Record<string, unknown>>>>('/admin/pending/secondhand')
}

export function reviewSecondhand(id: number | string, action: ReviewAction, reason = '') {
  return api.put<ApiResponse<null>>(`/admin/review/secondhand/${id}`, null, { params: { action, reason } })
}

export function getPendingQA() {
  return api.get<ApiResponse<PaginatedData<Record<string, unknown>>>>('/admin/pending/qa')
}

export function reviewQA(id: number | string, action: ReviewAction, reason = '') {
  return api.put<ApiResponse<null>>(`/admin/review/qa/${id}`, null, { params: { action, reason } })
}

export function getPendingBuddies() {
  return api.get<ApiResponse<PaginatedData<Record<string, unknown>>>>('/admin/pending/buddies')
}

export function reviewBuddy(id: number | string, action: ReviewAction, reason = '') {
  return api.put<ApiResponse<null>>(`/admin/review/buddy/${id}`, null, { params: { action, reason } })
}

export function getAdminProducts(params: Record<string, unknown>) {
  return api.get<ApiResponse<PaginatedData<Record<string, unknown>>>>('/admin/products', { params })
}

export function toggleProductStatus(id: number | string, status: string) {
  return api.put<ApiResponse<null>>(`/admin/products/${id}/status`, null, { params: { status } })
}

export function updateProduct(id: number | string, data: Record<string, unknown>) {
  return api.put<ApiResponse<null>>(`/admin/products/${id}`, data)
}

export function getAdminUsers(params: Record<string, unknown>) {
  return api.get<ApiResponse<PaginatedData<UserInfo>>>('/admin/users', { params })
}

export function banUser(id: number | string, action: string) {
  return api.put<ApiResponse<null>>(`/admin/users/${id}/ban`, null, { params: { action } })
}

export function getAdminOrders(params: Record<string, unknown>) {
  return api.get<ApiResponse<PaginatedData<Order>>>('/admin/orders', { params })
}

export function esSync() {
  return api.post<ApiResponse<null>>('/admin/es/sync')
}

export function esRebuild() {
  return api.post<ApiResponse<null>>('/admin/es/rebuild')
}

export function getAdminRoutes(params: Record<string, unknown>) {
  return api.get<ApiResponse<PaginatedData<Record<string, unknown>>>>('/admin/routes', { params })
}

export function updateRouteStatus(id: number | string, status: string) {
  return api.put<ApiResponse<null>>(`/admin/routes/${id}/status`, null, { params: { status } })
}
