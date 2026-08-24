<script setup lang="ts">
import { ref, computed, onMounted, watch } from 'vue'
import { useRouter, useRoute, RouterView } from 'vue-router'
import { useAuthStore } from '../stores/auth'
import { useCartStore } from '../stores/cart'
import { useNotificationStore } from '../stores/notifications'
import NotificationPanel from '../components/NotificationPanel.vue'
import AiFloating from '../components/AiFloating.vue'
import EnvSidebarCard from '../components/EnvSidebarCard.vue'
import {
  MapLocation, ShoppingBag, PriceTag, UserFilled, ChatDotSquare,
  ShoppingCart, User, List, Setting, SwitchButton, Bell, Service,
  Search, Star, TrendCharts, Location, Calendar, Plus, ArrowRight,
  Sunny, Moon, Cloudy, DArrowLeft, DArrowRight, Medal, Collection,
  View, ChatLineSquare, Clock, Share, Trophy, Warning,
  Guide, Compass, Back, Ship, Notebook, Timer, Aim, HotWater, Suitcase
} from '@element-plus/icons-vue'

const router = useRouter()
const route = useRoute()
const authStore = useAuthStore()
const cartStore = useCartStore()
const notifStore = useNotificationStore()

const sidebarCollapsed = ref<boolean>(false)
const notifVisible = ref<boolean>(false)
const aiVisible = ref<boolean>(false)
const routerViewKey = ref<number>(0)

// ── Hide sidebar on auth pages ──
const hideSidebar = computed<boolean>(() => {
  const path = route.path
  return path === '/login' || path === '/register'
})

// ── Top Nav Items ──
const navItems = [
  { path: '/routes', label: '路线', icon: MapLocation },
  { path: '/products', label: '装备', icon: ShoppingBag },
  { path: '/secondhand', label: '二手', icon: PriceTag },
  { path: '/buddy', label: '搭子', icon: UserFilled },
  { path: '/qa', label: '问答', icon: ChatDotSquare },
]

// ── Active nav detection ──
const activeNav = computed(() => {
  const path = route.path
  if (path === '/') return '/'
  const matched = navItems.find((item) => path.startsWith(item.path))
  return matched ? matched.path : '/'
})

// ── Which sidebar panel to show ──
const sidebarPanel = computed(() => {
  const path = route.path
  if (path === '/') return 'home'
  if (path.startsWith('/routes')) return 'routes'
  if (path.startsWith('/products')) return 'products'
  if (path.startsWith('/secondhand')) return 'secondhand'
  if (path.startsWith('/buddy')) return 'buddy'
  if (path.startsWith('/qa')) return 'qa'
  if (path.startsWith('/profile')) return 'profile'
  if (path.startsWith('/orders')) return 'orders'
  if (path.startsWith('/cart')) return 'cart'
  return 'home'
})

// ── Sidebar toggle ──
function toggleSidebar() {
  sidebarCollapsed.value = !sidebarCollapsed.value
}

// ── Navigation ──
function navigateTo(path) {
  router.push(path)
}

// ── Top nav: handle same-route clicks by forcing refresh ──
function handleNavClick(path, query = {}) {
  if (route.path.startsWith(path)) {
    // Already on this page — force refresh by incrementing key + replace
    routerViewKey.value++
    router.replace({ path, query })
  } else {
    router.push({ path, query })
  }
}

// ── Navigate with query params (for sidebar tags) ──
// NOTE: Do NOT increment routerViewKey here — that would cause the component
// to mount with the OLD route before the new query params are applied.
// The target component's watch on route.query handles the change correctly.
function navigateWithQuery(path, query) {
  router.push({ path, query })
}

function handleLogout() {
  authStore.logout()
  router.push('/')
}

function handleUserCommand(cmd: string) {
  if (cmd === 'logout') handleLogout()
  else router.push(cmd)
}

// ── Sidebar navigation data ──
// 注意：侧边栏仅提供导航链接和参考信息，不展示统计数据
// 所有数值类数据均来自后端 API，侧边栏不自行编造

const seasonTips = [
  { season: '夏', icon: Sunny, tip: '夏季登山注意防暑降温，携带充足饮水，避开正午高温时段出行。' },
  { season: '雨', icon: Cloudy, tip: '雨季出行前查看天气预报，携带防水装备，注意山洪和滑坡风险。' },
]

// ── Lifecycle ──
onMounted(() => {
  if (!hideSidebar.value && authStore.isLoggedIn && !authStore.isAdmin) {
    cartStore.fetchCart()
    notifStore.fetchUnreadCount()
  }
})
</script>

<template>
  <div class="user-layout">
    <!-- ═══════════════ TOP NAVIGATION ═══════════════ -->
    <header class="top-nav">
      <div class="nav-inner">
        <!-- Logo -->
        <div class="nav-logo" @click="navigateTo('/')">
          <span class="logo-icon">&#9968;</span>
          <span class="logo-text">山野智行</span>
        </div>

        <!-- Nav Links -->
        <nav class="nav-links">
          <a
            v-for="item in navItems"
            :key="item.path"
            class="nav-link"
            :class="{ active: activeNav === item.path }"
            @click="handleNavClick(item.path)"
          >
            <el-icon class="nav-link-icon"><component :is="item.icon" /></el-icon>
            <span>{{ item.label }}</span>
          </a>
        </nav>

        <!-- Right Actions -->
        <div class="nav-actions">
          <!-- AI Assistant Button -->
          <button class="ai-nav-btn" @click="aiVisible = !aiVisible">
            <span class="ai-btn-glow"></span>
            <el-icon :size="18"><Service /></el-icon>
            <span class="ai-btn-text">AI 助手</span>
          </button>

          <!-- Notification -->
          <el-badge
            v-if="authStore.isLoggedIn"
            :value="notifStore.unreadCount"
            :hidden="!notifStore.unreadCount"
            class="nav-badge"
          >
            <button class="nav-icon-btn" @click="notifVisible = true" title="通知">
              <el-icon :size="20"><Bell /></el-icon>
            </button>
          </el-badge>

          <!-- Cart -->
          <el-badge
            v-if="authStore.isLoggedIn && !authStore.isAdmin"
            :value="cartStore.totalCount"
            :hidden="!cartStore.totalCount"
            class="nav-badge"
          >
            <button class="nav-icon-btn" @click="navigateTo('/cart')" title="购物车">
              <el-icon :size="20"><ShoppingCart /></el-icon>
            </button>
          </el-badge>

          <!-- Guest -->
          <template v-if="!authStore.isLoggedIn">
            <el-button class="nav-btn-outline" size="small" @click="navigateTo('/login')">登录</el-button>
            <el-button type="primary" size="small" @click="navigateTo('/register')">注册</el-button>
          </template>

          <!-- User Menu -->
          <el-dropdown v-if="authStore.isLoggedIn" trigger="click" @command="handleUserCommand">
            <span class="nav-user-trigger">
              <el-icon :size="20"><User /></el-icon>
              <span class="nav-username">{{ authStore.user?.username || '用户' }}</span>
            </span>
            <template #dropdown>
              <el-dropdown-menu>
                <el-dropdown-item command="/profile">
                  <el-icon><User /></el-icon> 个人中心
                </el-dropdown-item>
                <el-dropdown-item command="/orders">
                  <el-icon><List /></el-icon> 我的订单
                </el-dropdown-item>
                <el-dropdown-item command="/messages">
                  <el-icon><Bell /></el-icon> 我的私信
                </el-dropdown-item>
                <el-dropdown-item v-if="authStore.isAdmin" command="/admin" divided>
                  <el-icon><Setting /></el-icon> 管理后台
                </el-dropdown-item>
                <el-dropdown-item command="logout" :divided="!authStore.isAdmin">
                  <el-icon><SwitchButton /></el-icon> 退出登录
                </el-dropdown-item>
              </el-dropdown-menu>
            </template>
          </el-dropdown>
        </div>
      </div>
    </header>

    <!-- ═══════════════ BODY: SIDEBAR + CONTENT ═══════════════ -->
    <div class="layout-body">
      <!-- ── Left Sidebar (hidden on login/register) ── -->
      <aside v-if="!hideSidebar" class="page-sidebar" :class="{ collapsed: sidebarCollapsed }">
        <!-- Collapse toggle -->
        <div class="sidebar-toggle-bar">
          <button class="sidebar-toggle-btn" @click="toggleSidebar" :title="sidebarCollapsed ? '展开侧栏' : '收起侧栏'">
            <el-icon :size="16">
              <DArrowLeft v-if="!sidebarCollapsed" />
              <DArrowRight v-else />
            </el-icon>
          </button>
          <span v-if="!sidebarCollapsed" class="sidebar-label">快捷面板</span>
        </div>

        <div v-if="!sidebarCollapsed" class="sidebar-content">
          <!-- 行前环境信息（全局）：当前定位 + 天气紧凑卡片 -->
          <EnvSidebarCard />

          <!-- ═══ HOME Sidebar ═══ -->
          <template v-if="sidebarPanel === 'home'">
            <!-- Welcome Card -->
            <div class="sb-card sb-welcome">
              <div class="sb-welcome-icon">&#9968;</div>
              <h3>探索山野</h3>
              <p>发现你的下一次户外冒险</p>
            </div>

            <!-- Season Tips -->
            <div class="sb-card">
              <div class="sb-card-header">
                <el-icon :size="16"><Sunny /></el-icon>
                <span>出行贴士</span>
              </div>
              <div
                v-for="tip in seasonTips"
                :key="tip.season"
                class="sb-tip-item"
              >
                <div class="sb-tip-icon">
                  <el-icon :size="14"><component :is="tip.icon" /></el-icon>
                </div>
                <p class="sb-tip-text">{{ tip.tip }}</p>
              </div>
            </div>

            <!-- Quick Links -->
            <div class="sb-card">
              <div class="sb-card-header">
                <el-icon :size="16"><Compass /></el-icon>
                <span>快捷入口</span>
              </div>
              <div class="sb-link-list">
                <div class="sb-link-item" @click="navigateTo('/qa/post')">
                  <el-icon><Plus /></el-icon>
                  <span>发布经验</span>
                </div>
                <div class="sb-link-item" @click="navigateTo('/secondhand')">
                  <el-icon><PriceTag /></el-icon>
                  <span>淘二手装备</span>
                </div>
                <div class="sb-link-item" @click="navigateTo('/buddy')">
                  <el-icon><UserFilled /></el-icon>
                  <span>找徒步搭子</span>
                </div>
              </div>
            </div>

            <!-- Popular Search Tags -->
            <div class="sb-card">
              <div class="sb-card-header">
                <el-icon :size="16"><TrendCharts /></el-icon>
                <span>热门搜索</span>
              </div>
              <div class="sb-tags">
                <span class="sb-tag" @click="navigateWithQuery('/routes', { keyword: '武功山' })">武功山</span>
                <span class="sb-tag" @click="navigateWithQuery('/routes', { keyword: '四姑娘山' })">四姑娘山</span>
                <span class="sb-tag" @click="navigateWithQuery('/routes', { keyword: '徽杭古道' })">徽杭古道</span>
                <span class="sb-tag" @click="navigateWithQuery('/products', { keyword: '冲锋衣' })">冲锋衣</span>
                <span class="sb-tag" @click="navigateWithQuery('/products', { keyword: '登山杖' })">登山杖</span>
                <span class="sb-tag" @click="navigateWithQuery('/qa', { keyword: '新手入门' })">新手入门</span>
              </div>
            </div>
          </template>

          <!-- ═══ ROUTES Sidebar ═══ -->
          <template v-if="sidebarPanel === 'routes'">
            <!-- Difficulty Guide -->
            <div class="sb-card">
              <div class="sb-card-header">
                <el-icon :size="16"><Guide /></el-icon>
                <span>难度指南</span>
              </div>
              <div class="sb-difficulty-list">
                <div class="sb-diff-item easy">
                  <span class="sb-diff-dot"></span>
                  <div class="sb-diff-info">
                    <strong>简单</strong>
                    <p>适合新手，路况良好</p>
                  </div>
                  <span class="sb-diff-badge easy-badge">休闲</span>
                </div>
                <div class="sb-diff-item medium">
                  <span class="sb-diff-dot"></span>
                  <div class="sb-diff-info">
                    <strong>中等</strong>
                    <p>有一定爬升，需基础体能</p>
                  </div>
                  <span class="sb-diff-badge medium-badge">进阶</span>
                </div>
                <div class="sb-diff-item hard">
                  <span class="sb-diff-dot"></span>
                  <div class="sb-diff-info">
                    <strong>困难</strong>
                    <p>高强度，需丰富经验</p>
                  </div>
                  <span class="sb-diff-badge hard-badge">挑战</span>
                </div>
              </div>
            </div>

            <!-- Category Quick Links -->
            <div class="sb-card">
              <div class="sb-card-header">
                <el-icon :size="16"><Collection /></el-icon>
                <span>路线分类</span>
              </div>
              <div class="sb-tags">
                <span class="sb-tag" @click="navigateWithQuery('/routes', { category: 'short' })">短途休闲</span>
                <span class="sb-tag" @click="navigateWithQuery('/routes', { category: 'day_hike' })">一日登山</span>
                <span class="sb-tag" @click="navigateWithQuery('/routes', { category: 'heavy' })">重装反穿</span>
                <span class="sb-tag" @click="navigateWithQuery('/routes', { category: 'camping' })">露营长线</span>
              </div>
            </div>

            <!-- Difficulty Quick Filter -->
            <div class="sb-card">
              <div class="sb-card-header">
                <el-icon :size="16"><Star /></el-icon>
                <span>按难度筛选</span>
              </div>
              <div class="sb-tags">
                <span class="sb-tag" @click="navigateWithQuery('/routes', { difficulty: 'easy' })">简单</span>
                <span class="sb-tag" @click="navigateWithQuery('/routes', { difficulty: 'medium' })">中等</span>
                <span class="sb-tag" @click="navigateWithQuery('/routes', { difficulty: 'hard' })">困难</span>
              </div>
            </div>
          </template>

          <!-- ═══ PRODUCTS Sidebar ═══ -->
          <template v-if="sidebarPanel === 'products'">
            <!-- Category Links -->
            <div class="sb-card">
              <div class="sb-card-header">
                <el-icon :size="16"><Collection /></el-icon>
                <span>装备分类</span>
              </div>
              <div class="sb-category-list">
                <div class="sb-cat-item" @click="navigateWithQuery('/products', { category: 'clothing' })">
                  <span class="sb-cat-icon">&#128085;</span>
                  <span>速干服饰</span>
                  <el-icon :size="12"><ArrowRight /></el-icon>
                </div>
                <div class="sb-cat-item" @click="navigateWithQuery('/products', { category: 'protection' })">
                  <span class="sb-cat-icon">&#127939;</span>
                  <span>登山护具</span>
                  <el-icon :size="12"><ArrowRight /></el-icon>
                </div>
                <div class="sb-cat-item" @click="navigateWithQuery('/products', { category: 'camping' })">
                  <span class="sb-cat-icon">&#9978;</span>
                  <span>露营配件</span>
                  <el-icon :size="12"><ArrowRight /></el-icon>
                </div>
                <div class="sb-cat-item" @click="navigateWithQuery('/products', { category: 'food' })">
                  <span class="sb-cat-icon">&#127828;</span>
                  <span>路餐零食</span>
                  <el-icon :size="12"><ArrowRight /></el-icon>
                </div>
              </div>
            </div>

            <!-- Price Tips -->
            <div class="sb-card sb-tips-card">
              <div class="sb-card-header">
                <el-icon :size="16"><Aim /></el-icon>
                <span>选购建议</span>
              </div>
              <p class="sb-tip-text">新手建议从基础装备入手：一双好的徒步鞋是最重要的投资，其次是根据季节选择合适的衣物。</p>
            </div>
          </template>

          <!-- ═══ SECONDHAND Sidebar ═══ -->
          <template v-if="sidebarPanel === 'secondhand'">
            <!-- Post Call-to-Action -->
            <div class="sb-card sb-cta-card" @click="navigateWithQuery('/secondhand', { action: 'post' })" style="cursor: pointer">
              <div class="sb-cta-icon">&#128260;</div>
              <h4>闲置装备变现</h4>
              <p>把你的闲置装备卖给需要的人</p>
              <el-button type="primary" size="small" style="width: 100%; pointer-events: none">
                <el-icon><Plus /></el-icon> 发布二手
              </el-button>
            </div>

            <!-- Condition Guide -->
            <div class="sb-card">
              <div class="sb-card-header">
                <el-icon :size="16"><View /></el-icon>
                <span>成色说明</span>
              </div>
              <div class="sb-condition-list">
                <div class="sb-cond-item">
                  <span class="sb-cond-dot new"></span>
                  <span>几乎全新</span>
                  <span class="sb-cond-desc">使用1-2次</span>
                </div>
                <div class="sb-cond-item">
                  <span class="sb-cond-dot used"></span>
                  <span>轻微使用</span>
                  <span class="sb-cond-desc">正常使用痕迹</span>
                </div>
                <div class="sb-cond-item">
                  <span class="sb-cond-dot worn"></span>
                  <span>正常磨损</span>
                  <span class="sb-cond-desc">功能完好有磨损</span>
                </div>
              </div>
            </div>

            <!-- Category Quick Links -->
            <div class="sb-card">
              <div class="sb-card-header">
                <el-icon :size="16"><Collection /></el-icon>
                <span>分类浏览</span>
              </div>
              <div class="sb-tags">
                <span class="sb-tag" @click="navigateWithQuery('/secondhand', { category: 'clothing' })">速干服饰</span>
                <span class="sb-tag" @click="navigateWithQuery('/secondhand', { category: 'protection' })">登山护具</span>
                <span class="sb-tag" @click="navigateWithQuery('/secondhand', { category: 'camping' })">露营配件</span>
                <span class="sb-tag" @click="navigateWithQuery('/secondhand', { category: 'food' })">路餐零食</span>
              </div>
            </div>

            <!-- Safety Tips -->
            <div class="sb-card sb-tips-card">
              <div class="sb-card-header">
                <el-icon :size="16"><Warning /></el-icon>
                <span>交易提醒</span>
              </div>
              <p class="sb-tip-text">建议通过平台担保交易，见面交易选择公共场所，仔细检查装备状况后再付款。</p>
            </div>
          </template>

          <!-- ═══ BUDDY Sidebar ═══ -->
          <template v-if="sidebarPanel === 'buddy'">
            <!-- Post CTA -->
            <div class="sb-card sb-cta-card" @click="navigateWithQuery('/buddy', { action: 'post' })" style="cursor: pointer">
              <div class="sb-cta-icon">&#128101;</div>
              <h4>找徒步搭子</h4>
              <p>发布招募，找到同行的伙伴</p>
              <el-button type="primary" size="small" style="width: 100%; pointer-events: none">
                <el-icon><Plus /></el-icon> 发布招募
              </el-button>
            </div>

            <!-- Fitness Guide -->
            <div class="sb-card">
              <div class="sb-card-header">
                <el-icon :size="16"><TrendCharts /></el-icon>
                <span>体能等级</span>
              </div>
              <div class="sb-fitness-list">
                <div class="sb-fit-item">
                  <span class="sb-fit-dot easy"></span>
                  <div>
                    <strong>轻松休闲</strong>
                    <p>适合新手，散步级</p>
                  </div>
                </div>
                <div class="sb-fit-item">
                  <span class="sb-fit-dot medium"></span>
                  <div>
                    <strong>中等强度</strong>
                    <p>需规律锻炼基础</p>
                  </div>
                </div>
                <div class="sb-fit-item">
                  <span class="sb-fit-dot hard"></span>
                  <div>
                    <strong>高强度挑战</strong>
                    <p>需丰富户外经验</p>
                  </div>
                </div>
              </div>
            </div>

            <!-- Safety Reminder -->
            <div class="sb-card sb-tips-card">
              <div class="sb-card-header">
                <el-icon :size="16"><Warning /></el-icon>
                <span>安全须知</span>
              </div>
              <p class="sb-tip-text">出发前确认搭子身份信息，告知亲友行程计划，购买户外保险，携带必要的安全装备和急救包。</p>
            </div>
          </template>

          <!-- ═══ QA Sidebar ═══ -->
          <template v-if="sidebarPanel === 'qa'">
            <!-- Post CTA -->
            <div class="sb-card sb-cta-card" @click="navigateTo('/qa/post')" style="cursor: pointer">
              <div class="sb-cta-icon">&#128172;</div>
              <h4>分享经验</h4>
              <p>分享你的户外知识和经验</p>
              <el-button type="primary" size="small" style="width: 100%; pointer-events: none">
                <el-icon><Plus /></el-icon> 发布内容
              </el-button>
            </div>

            <!-- Category Links -->
            <div class="sb-card">
              <div class="sb-card-header">
                <el-icon :size="16"><Notebook /></el-icon>
                <span>问答分类</span>
              </div>
              <div class="sb-tags">
                <span class="sb-tag" @click="navigateWithQuery('/qa', { category: 'risk' })">路线攻略</span>
                <span class="sb-tag" @click="navigateWithQuery('/qa', { category: 'clothing' })">装备评测</span>
                <span class="sb-tag" @click="navigateWithQuery('/qa', { category: 'emergency' })">安全须知</span>
                <span class="sb-tag" @click="navigateWithQuery('/qa', { category: 'beginner' })">营地推荐</span>
                <span class="sb-tag" @click="navigateWithQuery('/qa', { category: 'maintenance' })">路餐分享</span>
                <span class="sb-tag" @click="navigateWithQuery('/qa', { category: 'team' })">其他</span>
              </div>
            </div>

            <!-- Type Filter -->
            <div class="sb-card">
              <div class="sb-card-header">
                <el-icon :size="16"><TrendCharts /></el-icon>
                <span>按类型筛选</span>
              </div>
              <div class="sb-tags">
                <span class="sb-tag" @click="navigateWithQuery('/qa', { type: 'experience' })">经验分享</span>
                <span class="sb-tag" @click="navigateWithQuery('/qa', { type: 'question' })">提问求助</span>
              </div>
            </div>
          </template>

          <!-- ═══ PROFILE / ORDERS / CART Sidebar (minimal) ═══ -->
          <template v-if="['profile', 'orders', 'cart'].includes(sidebarPanel)">
            <div class="sb-card">
              <div class="sb-card-header">
                <el-icon :size="16"><User /></el-icon>
                <span>我的菜单</span>
              </div>
              <div class="sb-link-list">
                <div class="sb-link-item" :class="{ active: sidebarPanel === 'profile' }" @click="navigateTo('/profile')">
                  <el-icon><User /></el-icon>
                  <span>个人中心</span>
                </div>
                <div class="sb-link-item" :class="{ active: sidebarPanel === 'orders' }" @click="navigateTo('/orders')">
                  <el-icon><List /></el-icon>
                  <span>我的订单</span>
                </div>
                <div class="sb-link-item" :class="{ active: sidebarPanel === 'cart' }" @click="navigateTo('/cart')">
                  <el-icon><ShoppingCart /></el-icon>
                  <span>购物车</span>
                </div>
              </div>
            </div>
          </template>
        </div>

        <!-- Collapsed sidebar icons -->
        <div v-if="sidebarCollapsed" class="sidebar-collapsed-icons">
          <button
            v-for="item in navItems"
            :key="item.path"
            class="sb-collapsed-icon"
            :class="{ active: activeNav === item.path }"
            @click="navigateTo(item.path)"
            :title="item.label"
          >
            <el-icon :size="18"><component :is="item.icon" /></el-icon>
          </button>
          <button class="sb-collapsed-icon ai-icon" @click="aiVisible = true" title="AI 助手">
            <el-icon :size="18"><Service /></el-icon>
          </button>
        </div>
      </aside>

      <!-- ── Main Content ── -->
      <main class="main-content">
        <RouterView :key="routerViewKey" />
      </main>
    </div>

    <!-- ═══════════════ OVERLAYS ═══════════════ -->
    <NotificationPanel v-model:visible="notifVisible" />
    <AiFloating v-model="aiVisible" />
  </div>
</template>

<style scoped>
/* ═══════════════ LAYOUT ═══════════════ */
.user-layout {
  display: flex;
  flex-direction: column;
  min-height: 100vh;
  background: var(--cream, #f5f2ed);
}

/* ═══════════════ TOP NAVIGATION ═══════════════ */
.top-nav {
  position: sticky;
  top: 0;
  z-index: 1000;
  height: 60px;
  background: #fff;
  border-bottom: 1px solid #e8e0d5;
  box-shadow: 0 1px 12px rgba(93, 64, 55, 0.06);
  backdrop-filter: blur(8px);
}

.nav-inner {
  max-width: 1400px;
  margin: 0 auto;
  height: 100%;
  display: flex;
  align-items: center;
  padding: 0 24px;
  gap: 0;
}

/* Logo */
.nav-logo {
  display: flex;
  align-items: center;
  gap: 8px;
  cursor: pointer;
  flex-shrink: 0;
  margin-right: 32px;
  user-select: none;
}

.logo-icon {
  font-size: 26px;
  filter: drop-shadow(0 2px 2px rgba(26, 122, 68, 0.2));
}

.logo-text {
  font-size: 20px;
  font-weight: 800;
  color: #1a7a44;
  letter-spacing: 3px;
}

/* Nav Links */
.nav-links {
  display: flex;
  align-items: center;
  gap: 4px;
  flex: 1;
}

.nav-link {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 8px 16px;
  border-radius: 8px;
  font-size: 14px;
  font-weight: 500;
  color: #78716c;
  text-decoration: none;
  transition: all 0.2s ease;
  position: relative;
  white-space: nowrap;
}

.nav-link:hover {
  color: #1a7a44;
  background: rgba(26, 122, 68, 0.05);
}

.nav-link.active {
  color: #1a7a44;
  font-weight: 700;
  background: rgba(26, 122, 68, 0.08);
}

.nav-link.active::after {
  content: '';
  position: absolute;
  bottom: -1px;
  left: 50%;
  transform: translateX(-50%);
  width: 24px;
  height: 3px;
  background: #1a7a44;
  border-radius: 3px 3px 0 0;
}

.nav-link-icon {
  font-size: 16px;
}

/* AI Button */
.nav-actions {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-shrink: 0;
  margin-left: 16px;
}

.ai-nav-btn {
  position: relative;
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 7px 16px;
  border-radius: 20px;
  border: none;
  cursor: pointer;
  font-size: 13px;
  font-weight: 600;
  color: #fff;
  background: linear-gradient(135deg, #1a7a44 0%, #219a52 50%, #1a7a44 100%);
  background-size: 200% 200%;
  animation: aiGradient 3s ease infinite;
  overflow: hidden;
  transition: all 0.3s ease;
  box-shadow: 0 2px 12px rgba(26, 122, 68, 0.25);
}

.ai-btn-glow {
  position: absolute;
  inset: 0;
  background: radial-gradient(circle at 30% 50%, rgba(255,255,255,0.2) 0%, transparent 60%);
  pointer-events: none;
}

.ai-nav-btn:hover {
  transform: translateY(-1px);
  box-shadow: 0 4px 20px rgba(26, 122, 68, 0.35);
}

@keyframes aiGradient {
  0%, 100% { background-position: 0% 50%; }
  50% { background-position: 100% 50%; }
}

.ai-btn-text {
  font-size: 13px;
}

/* Nav Icon Buttons */
.nav-icon-btn {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 36px;
  height: 36px;
  border-radius: 50%;
  border: none;
  background: transparent;
  color: #78716c;
  cursor: pointer;
  transition: all 0.2s;
}

.nav-icon-btn:hover {
  background: #f5f2ed;
  color: #1a7a44;
}

.nav-badge {
  display: flex;
  align-items: center;
}

.nav-badge :deep(.el-badge__content) {
  background: #e67e22;
  border: 2px solid #fff;
}

/* Nav Buttons */
.nav-btn-outline {
  border-color: #1a7a44;
  color: #1a7a44;
  background: transparent;
  font-size: 13px;
}

.nav-btn-outline:hover {
  background: #e8f5e9;
  border-color: #1a7a44;
  color: #1a7a44;
}

.nav-user-trigger {
  display: flex;
  align-items: center;
  gap: 6px;
  cursor: pointer;
  color: #555;
  font-size: 14px;
  padding: 6px 10px;
  border-radius: 8px;
  user-select: none;
  white-space: nowrap;
}

.nav-user-trigger:hover {
  background: #f5f2ed;
  color: #1a7a44;
}

.nav-username {
  max-width: 80px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

/* ═══════════════ BODY LAYOUT ═══════════════ */
.layout-body {
  display: flex;
  flex: 1;
  max-width: 1400px;
  margin: 0 auto;
  width: 100%;
}

/* ═══════════════ SIDEBAR ═══════════════ */
.page-sidebar {
  width: 260px;
  flex-shrink: 0;
  background: #faf8f5;
  border-right: 1px solid #e8e0d5;
  display: flex;
  flex-direction: column;
  transition: width 0.3s cubic-bezier(0.4, 0, 0.2, 1);
  overflow: hidden;
  position: sticky;
  top: 60px;
  height: calc(100vh - 60px);
}

.page-sidebar.collapsed {
  width: 52px;
}

.sidebar-toggle-bar {
  display: flex;
  align-items: center;
  padding: 8px 12px;
  border-bottom: 1px solid #e8e0d5;
  gap: 8px;
  flex-shrink: 0;
}

.sidebar-toggle-btn {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 28px;
  height: 28px;
  border-radius: 6px;
  border: 1px solid #e8e0d5;
  background: #fff;
  color: #78716c;
  cursor: pointer;
  transition: all 0.2s;
  flex-shrink: 0;
}

.sidebar-toggle-btn:hover {
  background: #e8f5e9;
  color: #1a7a44;
  border-color: #1a7a44;
}

.sidebar-label {
  font-size: 12px;
  color: #bbb;
  font-weight: 500;
  letter-spacing: 1px;
  text-transform: uppercase;
}

/* Sidebar Content */
.sidebar-content {
  flex: 1;
  overflow-y: auto;
  padding: 12px;
  scrollbar-width: thin;
  scrollbar-color: #d5cdc0 transparent;
}

.sidebar-content::-webkit-scrollbar {
  width: 4px;
}

.sidebar-content::-webkit-scrollbar-thumb {
  background: #d5cdc0;
  border-radius: 4px;
}

/* Sidebar Cards */
.sb-card {
  background: #fff;
  border-radius: 10px;
  padding: 14px;
  margin-bottom: 12px;
  border: 1px solid #f0ebe0;
  transition: box-shadow 0.2s;
}

.sb-card:hover {
  box-shadow: 0 2px 12px rgba(93, 64, 55, 0.06);
}

.sb-card-header {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 14px;
  font-weight: 700;
  color: #3e3232;
  margin-bottom: 12px;
  padding-bottom: 10px;
  border-bottom: 1px solid #f5f2ed;
}

.sb-card-header .el-icon {
  color: #1a7a44;
}

.sb-card-footer {
  margin-top: 10px;
  padding-top: 10px;
  border-top: 1px solid #f5f2ed;
  font-size: 12px;
  color: #1a7a44;
  font-weight: 600;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 4px;
  cursor: pointer;
  transition: color 0.2s;
}

.sb-card-footer:hover {
  color: #145a32;
}

/* Welcome Card */
.sb-welcome {
  text-align: center;
  background: linear-gradient(160deg, #f8fdf7 0%, #e8f5e9 100%);
  border-color: #c8e6d0;
}

.sb-welcome-icon {
  font-size: 36px;
  margin-bottom: 6px;
}

.sb-welcome h3 {
  font-size: 16px;
  font-weight: 700;
  color: #1a7a44;
  margin: 0 0 4px;
}

.sb-welcome p {
  font-size: 12px;
  color: #78716c;
  margin: 0 0 12px;
}

/* Stats Row */
.sb-stats-row {
  display: flex;
  gap: 8px;
}

.sb-stat {
  flex: 1;
  text-align: center;
  background: #fff;
  border-radius: 8px;
  padding: 8px 4px;
  border: 1px solid #f0ebe0;
}

.sb-stat-num {
  display: block;
  font-size: 16px;
  font-weight: 800;
  color: #1a7a44;
}

.sb-stat-label {
  display: block;
  font-size: 11px;
  color: #999;
  margin-top: 2px;
}

/* Tags */
.sb-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.sb-tag {
  display: inline-flex;
  align-items: center;
  gap: 2px;
  padding: 4px 10px;
  background: #f5f2ed;
  border-radius: 14px;
  font-size: 12px;
  color: #78716c;
  cursor: pointer;
  transition: all 0.2s;
  border: 1px solid transparent;
}

.sb-tag:hover {
  background: #e8f5e9;
  color: #1a7a44;
  border-color: #c8e6d0;
}

.sb-tag sup {
  font-size: 10px;
  color: #bbb;
  margin-left: 2px;
}

/* Link List */
.sb-link-list {
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.sb-link-item {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 10px 12px;
  border-radius: 8px;
  font-size: 13px;
  font-weight: 500;
  color: #555;
  cursor: pointer;
  transition: all 0.2s;
}

.sb-link-item:hover {
  background: #f5f2ed;
  color: #1a7a44;
}

.sb-link-item.active {
  background: #e8f5e9;
  color: #1a7a44;
  font-weight: 600;
}

.sb-link-item .el-icon {
  font-size: 16px;
  flex-shrink: 0;
}

/* Category List */
.sb-category-list {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.sb-cat-item {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 10px 12px;
  border-radius: 8px;
  font-size: 13px;
  font-weight: 500;
  color: #555;
  cursor: pointer;
  transition: all 0.2s;
}

.sb-cat-item:hover {
  background: #f5f2ed;
  color: #1a7a44;
}

.sb-cat-item .el-icon {
  margin-left: auto;
  color: #ccc;
  transition: transform 0.2s;
}

.sb-cat-item:hover .el-icon {
  transform: translateX(3px);
  color: #1a7a44;
}

.sb-cat-icon {
  font-size: 18px;
  flex-shrink: 0;
}

/* Route List */
.sb-route-list {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.sb-route-item {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 8px 10px;
  border-radius: 8px;
  cursor: pointer;
  transition: all 0.2s;
}

.sb-route-item:hover {
  background: #f5f2ed;
}

.sb-route-rank {
  width: 20px;
  height: 20px;
  display: flex;
  align-items: center;
  justify-content: center;
  border-radius: 6px;
  background: #f5f2ed;
  font-size: 11px;
  font-weight: 700;
  color: #999;
  flex-shrink: 0;
}

.sb-route-item:nth-child(1) .sb-route-rank { background: #fef3e2; color: #e67e22; }
.sb-route-item:nth-child(2) .sb-route-rank { background: #f0f0f0; color: #888; }
.sb-route-item:nth-child(3) .sb-route-rank { background: #fdf2e0; color: #c9893c; }

.sb-route-info {
  flex: 1;
  min-width: 0;
}

.sb-route-name {
  display: block;
  font-size: 13px;
  font-weight: 600;
  color: #3e3232;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.sb-route-meta {
  display: flex;
  align-items: center;
  gap: 6px;
  margin-top: 4px;
}

.sb-route-likes {
  display: flex;
  align-items: center;
  gap: 2px;
  font-size: 11px;
  color: #bbb;
}

/* Product List */
.sb-product-list {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.sb-prod-item {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 8px 10px;
  border-radius: 8px;
  cursor: pointer;
  transition: all 0.2s;
}

.sb-prod-item:hover {
  background: #f5f2ed;
}

.sb-prod-rank {
  width: 20px;
  height: 20px;
  display: flex;
  align-items: center;
  justify-content: center;
  border-radius: 6px;
  background: #f5f2ed;
  font-size: 11px;
  font-weight: 700;
  color: #999;
  flex-shrink: 0;
}

.sb-prod-rank.top { background: #fef3e2; color: #e67e22; }

.sb-prod-info {
  flex: 1;
  min-width: 0;
}

.sb-prod-name {
  display: block;
  font-size: 13px;
  font-weight: 600;
  color: #3e3232;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.sb-prod-price {
  display: block;
  font-size: 13px;
  font-weight: 700;
  color: #f56c6c;
  margin-top: 2px;
}

.sb-prod-sold {
  font-size: 11px;
  color: #bbb;
  flex-shrink: 0;
}

/* Difficulty Guide */
.sb-difficulty-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.sb-diff-item {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 10px 12px;
  border-radius: 8px;
  background: #faf8f5;
  transition: all 0.2s;
}

.sb-diff-item:hover {
  background: #f5f2ed;
}

.sb-diff-dot {
  width: 10px;
  height: 10px;
  border-radius: 50%;
  flex-shrink: 0;
}

.sb-diff-item.easy .sb-diff-dot { background: #67c23a; }
.sb-diff-item.medium .sb-diff-dot { background: #e6a23c; }
.sb-diff-item.hard .sb-diff-dot { background: #f56c6c; }

.sb-diff-info {
  flex: 1;
}

.sb-diff-info strong {
  display: block;
  font-size: 13px;
  color: #3e3232;
}

.sb-diff-info p {
  margin: 2px 0 0;
  font-size: 11px;
  color: #999;
}

.sb-diff-badge {
  font-size: 10px;
  padding: 2px 8px;
  border-radius: 10px;
  font-weight: 600;
}

.easy-badge { background: #e8f5e9; color: #67c23a; }
.medium-badge { background: #fef3e2; color: #e6a23c; }
.hard-badge { background: #fef0f0; color: #f56c6c; }

/* Condition List */
.sb-condition-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.sb-cond-item {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 8px 10px;
  border-radius: 8px;
  background: #faf8f5;
  font-size: 13px;
  color: #555;
}

.sb-cond-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  flex-shrink: 0;
}

.sb-cond-dot.new { background: #67c23a; }
.sb-cond-dot.used { background: #e6a23c; }
.sb-cond-dot.worn { background: #909399; }

.sb-cond-desc {
  margin-left: auto;
  font-size: 11px;
  color: #bbb;
}

/* Fitness List */
.sb-fitness-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.sb-fit-item {
  display: flex;
  align-items: flex-start;
  gap: 10px;
  padding: 10px 12px;
  border-radius: 8px;
  background: #faf8f5;
}

.sb-fit-dot {
  width: 10px;
  height: 10px;
  border-radius: 50%;
  flex-shrink: 0;
  margin-top: 4px;
}

.sb-fit-dot.easy { background: #67c23a; }
.sb-fit-dot.medium { background: #e6a23c; }
.sb-fit-dot.hard { background: #f56c6c; }

.sb-fit-item strong {
  display: block;
  font-size: 13px;
  color: #3e3232;
}

.sb-fit-item p {
  margin: 2px 0 0;
  font-size: 11px;
  color: #999;
}

/* CTA Card */
.sb-cta-card {
  text-align: center;
  background: linear-gradient(160deg, #fef9f3 0%, #fdf5e8 100%);
  border-color: #fad7a0;
}

.sb-cta-icon {
  font-size: 32px;
  margin-bottom: 4px;
}

.sb-cta-card h4 {
  font-size: 15px;
  font-weight: 700;
  color: #3e3232;
  margin: 0 0 4px;
}

.sb-cta-card p {
  font-size: 12px;
  color: #999;
  margin: 0 0 12px;
}

/* Tips Card */
.sb-tips-card {
  background: #fefdf8;
  border-color: #f5ebd8;
}

/* Tip Item */
.sb-tip-item {
  display: flex;
  gap: 8px;
  padding: 8px 0;
  border-bottom: 1px solid #f5f2ed;
}

.sb-tip-item:last-child {
  border-bottom: none;
  padding-bottom: 0;
}

.sb-tip-icon {
  flex-shrink: 0;
  width: 24px;
  height: 24px;
  display: flex;
  align-items: center;
  justify-content: center;
  border-radius: 6px;
  background: #e8f5e9;
  color: #1a7a44;
}

.sb-tip-text {
  margin: 0;
  font-size: 12px;
  color: #78716c;
  line-height: 1.5;
}

/* Collapsed Sidebar Icons */
.sidebar-collapsed-icons {
  display: flex;
  flex-direction: column;
  align-items: center;
  padding: 12px 4px;
  gap: 8px;
}

.sb-collapsed-icon {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 36px;
  height: 36px;
  border-radius: 8px;
  border: none;
  background: transparent;
  color: #78716c;
  cursor: pointer;
  transition: all 0.2s;
}

.sb-collapsed-icon:hover {
  background: #f5f2ed;
  color: #1a7a44;
}

.sb-collapsed-icon.active {
  background: #e8f5e9;
  color: #1a7a44;
}

.sb-collapsed-icon.ai-icon {
  margin-top: 8px;
  border-top: 1px solid #e8e0d5;
  padding-top: 14px;
  width: 100%;
  border-radius: 0;
  color: #1a7a44;
}

/* ═══════════════ MAIN CONTENT ═══════════════ */
.main-content {
  flex: 1;
  min-width: 0;
  padding: 24px;
  overflow-y: auto;
}

/* ═══════════════ RESPONSIVE ═══════════════ */
@media (max-width: 1024px) {
  .page-sidebar {
    width: 240px;
  }

  .page-sidebar.collapsed {
    width: 48px;
  }

  .nav-links {
    gap: 0;
  }

  .nav-link {
    padding: 8px 10px;
    font-size: 13px;
  }

  .nav-link-icon {
    font-size: 15px;
  }

  .ai-btn-text {
    display: none;
  }

  .ai-nav-btn {
    padding: 7px 10px;
    border-radius: 50%;
    width: 34px;
    height: 34px;
    justify-content: center;
  }
}

@media (max-width: 768px) {
  .page-sidebar {
    display: none;
  }

  .nav-logo {
    margin-right: 16px;
  }

  .logo-text {
    font-size: 17px;
    letter-spacing: 1px;
  }

  .nav-link span {
    display: none;
  }

  .nav-link {
    padding: 8px;
  }

  .nav-link-icon {
    font-size: 18px;
  }

  .main-content {
    padding: 16px;
  }

  .nav-inner {
    padding: 0 12px;
  }
}
</style>
