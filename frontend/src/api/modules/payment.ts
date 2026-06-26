import api from '../index'
import type { ApiResponse } from '../../types'

export function payOrder(orderId: number | string) {
  return api.post<ApiResponse<Record<string, unknown>>>(`/payment/pay/${orderId}`)
}