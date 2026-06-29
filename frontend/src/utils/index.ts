import type { UserInfo } from '../types'

const TOKEN_KEY = 'shanye_access_token'
const REFRESH_KEY = 'shanye_refresh_token'
const USER_KEY = 'shanye_user'

export function getToken(): string | null {
  return localStorage.getItem(TOKEN_KEY)
}

export function setToken(token: string): void {
  localStorage.setItem(TOKEN_KEY, token)
}

export function removeToken(): void {
  localStorage.removeItem(TOKEN_KEY)
}

export function getRefreshToken(): string | null {
  return localStorage.getItem(REFRESH_KEY)
}

export function setRefreshToken(token: string): void {
  localStorage.setItem(REFRESH_KEY, token)
}

export function removeRefreshToken(): void {
  localStorage.removeItem(REFRESH_KEY)
}

export function clearAuth(): void {
  removeToken()
  removeRefreshToken()
  removeUser()
}

export function isLoggedIn(): boolean {
  return !!getToken()
}

export function getUser(): UserInfo | null {
  try {
    const raw = localStorage.getItem(USER_KEY)
    return raw ? (JSON.parse(raw) as UserInfo) : null
  } catch {
    return null
  }
}

export function setUser(user: UserInfo): void {
  localStorage.setItem(USER_KEY, JSON.stringify(user))
}

export function removeUser(): void {
  localStorage.removeItem(USER_KEY)
}

export function uniqueById<T>(items: T[]): T[] {
  const seen = new Set<number | string>()
  return items.filter((item) => {
    const itemId = (item as { id?: unknown }).id
    if (typeof itemId !== 'number' && typeof itemId !== 'string') return true
    if (seen.has(itemId)) return false
    seen.add(itemId)
    return true
  })
}

export function uniqueByFields<T>(items: T[], fields: string[]): T[] {
  const seen = new Set<string>()
  return items.filter((item) => {
    const record = item as Record<string, unknown>
    const key = fields.map((field) => String(record[field] ?? '')).join('|')
    if (!key.replace(/\|/g, '')) return true
    if (seen.has(key)) return false
    seen.add(key)
    return true
  })
}

export function normalizeImages(value: unknown, fallback = '/placeholder.svg'): string[] {
  let images: string[] = []
  if (Array.isArray(value)) {
    images = value.map((item) => String(item || '').trim())
  } else if (typeof value === 'string') {
    images = value.split(',').map((item) => item.trim())
  }

  const filtered = images.filter(Boolean)
  return filtered.length ? filtered : [fallback]
}

export function firstImage(value: unknown, fallback = '/placeholder.svg'): string {
  return normalizeImages(value, fallback)[0] || fallback
}

export const DIFFICULTY_MAP: Record<string, string> = {
  easy: '简单',
  medium: '中等',
  hard: '困难',
}

export const DIFFICULTY_TYPE_MAP: Record<string, string> = {
  easy: 'success',
  medium: 'warning',
  hard: 'danger',
}

export const PRODUCT_CATEGORY_MAP: Record<string, string> = {
  clothing: '速干服饰',
  protection: '登山护具',
  camping: '露营配件',
  food: '路餐零食',
}

export const PRODUCT_CONDITION_MAP: Record<string, string> = {
  new: '全新',
  like_new: '几乎全新',
  good: '轻微使用',
  fair: '正常磨损',
  worn: '明显磨损',
}

export const FITNESS_LEVEL_MAP: Record<string, string> = {
  beginner: '轻松休闲',
  medium: '中等强度',
  intense: '高强度挑战',
}

export const BUDDY_STATUS_MAP: Record<string, string> = {
  pending: '待审核',
  recruiting: '招募中',
  full: '已满员',
  completed: '已截止',
  cancelled: '已取消',
}

export const ROUTE_CATEGORY_MAP: Record<string, string> = {
  short: '短途休闲',
  day_hike: '一日登山',
  heavy: '重装反穿',
  camping: '露营长线',
}

export const QA_CATEGORY_MAP: Record<string, string> = {
  risk: '路线攻略',
  clothing: '装备评测',
  emergency: '安全须知',
  beginner: '营地推荐',
  maintenance: '路餐分享',
  team: '其他',
}

export const QA_TYPE_MAP: Record<string, string> = {
  experience: '经验分享',
  question: '提问求助',
  answer: '回复',
  经验: '经验分享',
  经验分享: '经验分享',
  提问: '提问求助',
  问题: '提问求助',
  回复: '回复',
}

export function getDifficultyLabel(val: string | undefined): string {
  return DIFFICULTY_MAP[val ?? ''] || val || '未知'
}

export function getDifficultyType(val: string | undefined): string {
  return DIFFICULTY_TYPE_MAP[val ?? ''] || 'info'
}

export function getProductCategoryLabel(val: string | undefined): string {
  return PRODUCT_CATEGORY_MAP[val ?? ''] || val || '未知'
}

export function getProductConditionLabel(val: string | undefined): string {
  return PRODUCT_CONDITION_MAP[val ?? ''] || val || '未知'
}

export function getFitnessLevelLabel(val: string | undefined): string {
  return FITNESS_LEVEL_MAP[val ?? ''] || val || '未知'
}

export function getBuddyStatusLabel(val: string | undefined): string {
  if (!val) return '招募中'
  return BUDDY_STATUS_MAP[val] || val
}

export function getRouteCategoryLabel(val: string | undefined): string {
  return ROUTE_CATEGORY_MAP[val ?? ''] || val || '未知'
}

export function getQACategoryLabel(val: string | undefined): string {
  return QA_CATEGORY_MAP[val ?? ''] || val || '未知'
}

export function getQATypeLabel(val: string | undefined): string {
  return QA_TYPE_MAP[val ?? ''] || val || '未知'
}
