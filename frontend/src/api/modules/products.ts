import api from '../index'
import type { ApiResponse, PaginatedData, Product } from '../../types'

export function getProducts(params: Record<string, unknown>) {
  return api.get<ApiResponse<PaginatedData<Product>>>('/products', { params })
}

export function getProductDetail(id: number | string) {
  return api.get<ApiResponse<Product>>(`/products/${id}`)
}