/** 统一 API 响应结构 */
export interface ApiResponse<T = unknown> {
  code: number
  msg: string
  data: T
}

/** 分页列表数据 */
export interface PaginatedData<T> {
  list: T[]
  total: number
  page: number
  page_size: number
}

/** 用户信息 */
export interface UserInfo {
  id: number
  username: string
  role: 'user' | 'admin'
  identity: string
  avatar?: string
  phone?: string
  email?: string
  created_at?: string
}

/** 登录请求 */
export interface LoginRequest {
  username: string
  password: string
}

/** 注册请求 */
export interface RegisterRequest {
  username: string
  password: string
  phone?: string
  email?: string
  sms_code: string
  identity?: string
}

/** 登录/注册响应 data */
export interface AuthResponseData {
  access_token: string
  refresh_token: string
  user: UserInfo
  redirect_hint?: string
}

/** 路线 */
export interface Route {
  id: number
  title: string
  name?: string
  cover?: string
  cover_image?: string
  images?: string[] | string
  difficulty: string
  distance?: number
  likes_count?: number
  description?: string
  category?: string
  status?: string
  created_at?: string
}

/** 商品 */
export interface Product {
  id: number
  name: string
  price: number
  image?: string
  images?: string[] | string
  cover?: string
  category?: string
  description?: string
  stock?: number
  status?: string
}

/** 二手商品 */
export interface SecondhandItem {
  id: number
  title: string
  name?: string
  price: number
  image?: string
  images?: string[] | string
  cover?: string
  condition?: string
  description?: string
  status?: string
  seller_id?: number
  created_at?: string
}

/** 搭子招募 */
export interface Buddy {
  id: number
  route_name?: string
  custom_route?: string
  departure_date?: string
  date?: string
  fitness_level?: string
  recruit_count?: number
  recruited_count?: number
  max_count?: number
  status: string
  description?: string
  creator_id?: number
  created_at?: string
}

/** 问答 */
export interface QA {
  id: number
  title: string
  content: string
  category?: string
  type?: string
  likes_count?: number
  replies_count?: number
  user_id?: number
  username?: string
  created_at?: string
}

/** 问答回复 */
export interface QAReply {
  id: number
  content: string
  user_id?: number
  username?: string
  created_at?: string
}

/** 订单 */
export interface Order {
  id: number
  order_no?: string
  status: string
  total_amount?: number
  items?: OrderItem[]
  created_at?: string
}

/** 订单项 */
export interface OrderItem {
  id?: number
  product_id?: number
  product_name?: string
  price: number
  quantity: number
  image?: string
}

/** 通知 */
export interface Notification {
  id: number
  type: string
  title: string
  content: string
  is_read: boolean
  target_type?: string
  target_id?: number
  created_at: string
}

/** 通知列表响应 */
export interface NotificationListData {
  list: Notification[]
  total?: number
}

/** 未读数量 */
export interface UnreadCountData {
  count: number
}

/** 仪表盘数据 */
export interface DashboardData {
  user_count?: number
  route_count?: number
  product_count?: number
  order_count?: number
  today_orders?: number
  revenue?: number
  [key: string]: unknown
}

/** 搭子申请审核操作 */
export type ApplicantAction = 'approve' | 'reject'

/** 内容审核操作 */
export type ReviewAction = 'approve' | 'reject'
