import api from '../index'
import type { ApiResponse } from '../../types'

export function getProfile() {
  return api.get<ApiResponse<Record<string, unknown>>>('/users/profile')
}

export function updateProfile(data: Record<string, unknown>) {
  return api.put<ApiResponse<Record<string, unknown>>>('/users/profile', data)
}

export function uploadAvatar(file: File) {
  const formData = new FormData()
  formData.append('file', file)
  return api.post<ApiResponse<{ avatar: string }>>('/users/profile/avatar', formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
  })
}

export function switchIdentity(identity: string) {
  return api.put<ApiResponse<Record<string, unknown>>>('/users/identity', { identity })
}

export function getFavorites() {
  return api.get<ApiResponse<Array<Record<string, unknown>>>>('/users/favorites')
}

export function addFavorite(targetType: string, targetId: number | string) {
  return api.post<ApiResponse<null>>('/users/favorites', { target_type: targetType, target_id: targetId })
}

export function removeFavorite(id: number | string) {
  return api.delete<ApiResponse<null>>(`/users/favorites/${id}`)
}
