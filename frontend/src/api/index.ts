import axios, { type AxiosResponse, type InternalAxiosRequestConfig } from 'axios'
import { getToken, getRefreshToken, setToken, setRefreshToken, clearAuth } from '../utils'
import type { ApiResponse } from '../types'

const api = axios.create({
  baseURL: '/api',
  timeout: 15000,
  headers: {
    'Content-Type': 'application/json',
  },
})

// 请求拦截器：附加 Bearer token
api.interceptors.request.use(
  (config: InternalAxiosRequestConfig) => {
    const token = getToken()
    if (token) {
      config.headers.Authorization = `Bearer ${token}`
    }
    return config
  },
  (error) => {
    return Promise.reject(error)
  }
)

// 是否正在刷新token（避免并发401时重复刷新）
let isRefreshing = false
let pendingRequests: Array<(token: string | null, err?: Error) => void> = []

function addPendingRequest(callback: (token: string | null, err?: Error) => void): void {
  pendingRequests.push(callback)
}

function resolvePendingRequests(token: string): void {
  pendingRequests.forEach((cb) => cb(token))
  pendingRequests = []
}

function rejectPendingRequests(): void {
  pendingRequests.forEach((cb) => cb(null, new Error('Token refresh failed')))
  pendingRequests = []
}

// 响应拦截器：检查业务状态码 + 401 自动刷新令牌
api.interceptors.response.use(
  (response: AxiosResponse<ApiResponse>) => {
    const body = response.data
    if (body && typeof body === 'object' && body.code !== undefined && body.code !== 200) {
      const err = new Error(body.msg || '请求失败') as Error & { response?: AxiosResponse }
      err.response = response
      return Promise.reject(err)
    }
    return response
  },
  async (error) => {
    const originalRequest = error.config as InternalAxiosRequestConfig & { _retry?: boolean }

    if (error.response && error.response.status === 401 && !originalRequest._retry) {
      if (originalRequest.url === '/auth/refresh') {
        clearAuth()
        window.location.href = '/login'
        return Promise.reject(error)
      }

      if (!isRefreshing) {
        isRefreshing = true
        originalRequest._retry = true

        const refreshToken = getRefreshToken()
        if (!refreshToken) {
          isRefreshing = false
          clearAuth()
          window.location.href = '/login'
          return Promise.reject(error)
        }

        try {
          const res = await axios.post<ApiResponse<{ access_token: string; refresh_token?: string }>>('/api/auth/refresh', {
            refresh_token: refreshToken,
          })
          const { access_token, refresh_token } = res.data.data
          setToken(access_token)
          if (refresh_token) setRefreshToken(refresh_token)
          isRefreshing = false
          resolvePendingRequests(access_token)

          originalRequest.headers.Authorization = `Bearer ${access_token}`
          return api(originalRequest)
        } catch (refreshError) {
          isRefreshing = false
          rejectPendingRequests()
          clearAuth()
          window.location.href = '/login'
          return Promise.reject(refreshError)
        }
      } else {
        return new Promise((resolve, reject) => {
          addPendingRequest((token, err) => {
            if (err) {
              reject(err)
            } else {
              originalRequest.headers.Authorization = `Bearer ${token}`
              resolve(api(originalRequest))
            }
          })
        })
      }
    }

    return Promise.reject(error)
  }
)

export default api