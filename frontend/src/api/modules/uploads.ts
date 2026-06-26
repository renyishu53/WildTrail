import api from '../index'
import type { ApiResponse } from '../../types'

export function uploadImage(file: File, scene = 'products') {
  const formData = new FormData()
  formData.append('file', file)
  return api.post<ApiResponse<{ url: string }>>('/uploads/image', formData, {
    params: { scene },
    headers: { 'Content-Type': 'multipart/form-data' },
  })
}
