import api from '../index'
import type { ApiResponse, PaginatedData, Order, OrderItem } from '../../types'

export function getCart() {
  return api.get<ApiResponse<OrderItem[]>>('/cart')
}

export function addToCart(data: { product_id: number; quantity: number }) {
  return api.post<ApiResponse<null>>('/cart', data)
}

export function updateCartItem(productId: number | string, quantity: number) {
  return api.put<ApiResponse<null>>(`/cart/${productId}`, { quantity })
}

export function removeCartItem(productId: number | string) {
  return api.delete<ApiResponse<null>>(`/cart/${productId}`)
}

export function clearCart() {
  return api.post<ApiResponse<null>>('/cart/clear')
}

export function createOrder() {
  return api.post<ApiResponse<Order>>('/orders')
}

export function getOrders(status?: string) {
  return api.get<ApiResponse<PaginatedData<Order>>>('/orders', { params: { status } })
}

export function getOrderDetail(id: number | string) {
  return api.get<ApiResponse<Order>>(`/orders/${id}`)
}

export function cancelOrder(id: number | string) {
  return api.put<ApiResponse<null>>(`/orders/${id}/cancel`)
}
