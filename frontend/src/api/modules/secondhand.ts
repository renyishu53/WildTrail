import api from '../index'
import type { ApiResponse, PaginatedData, SecondhandItem } from '../../types'

export function getSecondhandList(params: Record<string, unknown>) {
  return api.get<ApiResponse<PaginatedData<SecondhandItem>>>('/secondhand', { params })
}

export function getSecondhandDetail(id: number | string) {
  return api.get<ApiResponse<SecondhandItem>>(`/secondhand/${id}`)
}

export function createSecondhand(data: Record<string, unknown>) {
  return api.post<ApiResponse<SecondhandItem>>('/secondhand', data)
}

export function getMySecondhand(params: Record<string, unknown>) {
  return api.get<ApiResponse<PaginatedData<SecondhandItem>>>('/secondhand/my', { params })
}