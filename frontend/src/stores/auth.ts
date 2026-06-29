import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import type { UserInfo, RegisterRequest } from '../types'
import {
  getToken,
  setToken,
  removeToken,
  getRefreshToken,
  setRefreshToken,
  removeRefreshToken,
  clearAuth as clearAuthUtils,
  getUser,
  setUser,
  removeUser,
} from '../utils'
import { login as loginApi, smsLogin as smsLoginApi, register as registerApi, logout as logoutApi, getMe } from '../api/modules/auth'
import { switchIdentity as switchIdentityApi } from '../api/modules/users'

export const useAuthStore = defineStore('auth', () => {
  const user = ref<UserInfo | null>(getUser())
  const token = ref<string | null>(getToken())

  const isLoggedIn = computed<boolean>(() => !!token.value)

  const isAdmin = computed<boolean>(() => {
    return user.value !== null && user.value.role === 'admin'
  })

  async function login(username: string, password: string) {
    const res = await loginApi({ username, password })
    const { access_token, refresh_token, user: userData, redirect_hint } = res.data.data

    token.value = access_token
    setToken(access_token)
    setRefreshToken(refresh_token)

    user.value = userData
    setUser(userData)

    return { user: userData, redirectHint: redirect_hint || '/' }
  }

  async function loginBySms(phone: string, code: string) {
    const res = await smsLoginApi({ phone, code })
    const { access_token, refresh_token, user: userData, redirect_hint } = res.data.data

    token.value = access_token
    setToken(access_token)
    setRefreshToken(refresh_token)

    user.value = userData
    setUser(userData)

    return { user: userData, redirectHint: redirect_hint || '/' }
  }

  async function register(data: RegisterRequest) {
    const res = await registerApi(data)
    const { access_token, refresh_token, user: userData } = res.data.data

    token.value = access_token
    setToken(access_token)
    setRefreshToken(refresh_token)

    user.value = userData
    setUser(userData)

    return userData
  }

  async function logout() {
    try {
      await logoutApi()
    } catch {
      // 即使退出接口失败，也要清除本地状态
    }
    token.value = null
    user.value = null
    clearAuthUtils()
  }

  async function restoreSession() {
    if (!getToken()) {
      return null
    }
    try {
      const res = await getMe()
      const userData = res.data.data
      user.value = userData
      setUser(userData)
      token.value = getToken()
      return res.data
    } catch {
      clearAuthUtils()
      token.value = null
      user.value = null
      return null
    }
  }

  async function switchIdentity(identity: string) {
    const res = await switchIdentityApi(identity)
    const { access_token } = res.data.data as { access_token: string; identity?: string }
    const identityValue = (res.data.data as { identity?: string }).identity || identity

    token.value = access_token
    setToken(access_token)

    if (user.value) {
      user.value.identity = identityValue
      setUser(user.value)
    }

    return user.value
  }

  return {
    user,
    token,
    isLoggedIn,
    isAdmin,
    login,
    loginBySms,
    register,
    logout,
    restoreSession,
    switchIdentity,
  }
})
