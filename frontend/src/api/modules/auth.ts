import api from '../index'
import type { ApiResponse, AuthResponseData, UserInfo, LoginRequest, RegisterRequest } from '../../types'

export function login(data: LoginRequest) {
  return api.post<ApiResponse<AuthResponseData>>('/auth/login', data)
}

export function smsLogin(data: { phone: string; code: string }) {
  return api.post<ApiResponse<AuthResponseData>>('/auth/login/sms', data)
}

export function register(data: RegisterRequest) {
  return api.post<ApiResponse<AuthResponseData>>('/auth/register', data)
}

export function sendSmsCode(phone: string) {
  return api.post<ApiResponse<{ cooldown: number; request_id?: string; provider_code?: string }>>('/auth/sms/send', { phone })
}

export function sendLoginSmsCode(phone: string) {
  return api.post<ApiResponse<{ cooldown: number; request_id?: string; provider_code?: string }>>('/auth/sms/login/send', { phone })
}

export function checkSmsCode(phone: string, code: string) {
  return api.post<ApiResponse<{ verified: boolean }>>('/auth/sms/check', { phone, code })
}

export function logout() {
  return api.post<ApiResponse<null>>('/auth/logout')
}

export function refresh(token: string) {
  return api.post<ApiResponse<{ access_token: string; refresh_token?: string }>>('/auth/refresh', { refresh_token: token })
}

export function getMe() {
  return api.get<ApiResponse<UserInfo>>('/auth/me')
}
