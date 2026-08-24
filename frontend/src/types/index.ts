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
  status?: string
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
  elevation?: number
  region?: string
  season?: string
  views?: number
  likes?: number
  likes_count?: number
  favorites_count?: number
  description?: string
  supplies?: string
  risk_tips?: string
  category?: string
  status?: string
  publisher_id?: number
  comments?: Array<Record<string, unknown>>
  is_liked?: boolean
  is_favorited?: boolean
  created_at?: string
  updated_at?: string
  estimated_duration_hours?: number
  freshness_days?: number
  completeness_score?: number
  waypoints?: RouteWaypoint[]
}

export interface RouteWaypoint {
  id: number
  sequence: number
  name: string
  latitude?: number
  longitude?: number
  distance_from_start?: number
  elevation?: number
  note?: string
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
  sales?: number
  original_price?: number
  bundle_info?: string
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
  category?: string
  condition?: string
  description?: string
  stock?: number
  status?: string
  seller_id?: number
  seller_name?: string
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
  publisher_id?: number
  username?: string
  avatar?: string
  likes?: number
  likes_count?: number
  is_liked?: boolean
  favorites_count?: number
  views?: number
  applicant_count?: number
  approved_count?: number
  has_applied?: boolean
  apply_status?: string | null
  comments?: BuddyComment[]
  created_at?: string
}

export interface BuddyComment {
  id: number
  user_id: number
  username?: string
  avatar?: string
  content: string
  replies?: BuddyComment[]
  created_at?: string
}

/** 问答 */
export interface QA {
  id: number
  title: string
  content: string
  category?: string
  type?: string
  likes?: number
  likes_count?: number
  is_liked?: boolean
  favorites_count?: number
  views?: number
  replies_count?: number
  user_id?: number
  username?: string
  created_at?: string
}

/** 问答回复 */
export interface QAReply {
  id: number
  content: string
  likes?: number
  likes_count?: number
  is_liked?: boolean
  user_id?: number
  username?: string
  created_at?: string
}

/** 订单 */
export interface Order {
  id: number
  order_no?: string
  user_id?: number
  status: string
  total_amount?: number
  amount?: number
  items?: OrderItem[]
  items_summary?: string
  pay_url?: string
  pay_form?: string
  create_time?: string
  created_at?: string
}

/** 订单项 */
export interface OrderItem {
  id?: number
  product_id?: number
  name?: string
  product_name?: string
  price: number
  quantity: number
  stock?: number
  image?: string
  images?: string[] | string
  cover?: string
  is_secondhand?: boolean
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
  users?: number
  routes_published?: number
  products_listed?: number
  secondhand_listed?: number
  buddy_recruiting?: number
  qa_published?: number
  orders_paid?: number
  pending_routes?: number
  pending_secondhand?: number
  pending_qa?: number
}

/** 搭子申请审核操作 */
export type ApplicantAction = 'approve' | 'reject'

/** 内容审核操作 */
export type ReviewAction = 'approve' | 'reject'
