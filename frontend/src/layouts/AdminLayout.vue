<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { useRouter, useRoute, RouterView } from 'vue-router'
import { useAuthStore } from '../stores/auth'
import { useNotificationStore } from '../stores/notifications'
import NotificationPanel from '../components/NotificationPanel.vue'
import {
  DataAnalysis, DocumentChecked, ShoppingBag, User, List, ArrowDown, Bell,
  Back, SwitchButton, Setting, ChatDotRound, MapLocation
} from '@element-plus/icons-vue'

const router = useRouter()
const route = useRoute()
const authStore = useAuthStore()
const notifStore = useNotificationStore()

const isCollapsed = ref<boolean>(false)
const notifVisible = ref<boolean>(false)

const activeMenu = computed<string>(() => {
  const path = route.path
  if (path === '/admin') return '/admin'
  if (path.startsWith('/admin/review')) return '/admin/review'
  if (path.startsWith('/admin/products')) return '/admin/products'
  if (path.startsWith('/admin/users')) return '/admin/users'
  if (path.startsWith('/admin/orders')) return '/admin/orders'
  if (path.startsWith('/admin/notifications')) return '/admin/notifications'
  if (path.startsWith('/admin/routes')) return '/admin/routes'
  return '/admin'
})

function handleMenuSelect(index: string) {
  router.push(index)
}

async function handleLogout() {
  await authStore.logout()
  router.push('/login')
}

function goHome() {
  router.push('/')
}

function handleAdminCommand(cmd: string) {
  if (cmd === 'logout') handleLogout()
  else if (cmd === 'home') goHome()
  else router.push(cmd)
}

onMounted(() => {
  if (authStore.isLoggedIn) {
    notifStore.fetchUnreadCount()
  }
})
</script>

<template>
  <div class="admin-layout">
    <!-- Sidebar -->
    <aside class="admin-sidebar" :class="{ collapsed: isCollapsed }">
      <div class="sidebar-header">
        <span v-if="!isCollapsed" class="sidebar-logo">山野智行</span>
        <span v-else class="sidebar-logo-short">山</span>
      </div>

      <el-menu
        :default-active="activeMenu"
        :collapse="isCollapsed"
        class="sidebar-menu"
        background-color="#1a1f2e"
        text-color="#a3adc4"
        active-text-color="#ffffff"
        @select="handleMenuSelect"
      >
        <el-menu-item index="/admin">
          <el-icon><DataAnalysis /></el-icon>
          <template #title>仪表盘</template>
        </el-menu-item>
        <el-menu-item index="/admin/review">
          <el-icon><DocumentChecked /></el-icon>
          <template #title>内容审核</template>
        </el-menu-item>
        <el-menu-item index="/admin/routes">
          <el-icon><MapLocation /></el-icon>
          <template #title>路线管理</template>
        </el-menu-item>
        <el-menu-item index="/admin/products">
          <el-icon><ShoppingBag /></el-icon>
          <template #title>商品管理</template>
        </el-menu-item>
        <el-menu-item index="/admin/users">
          <el-icon><User /></el-icon>
          <template #title>用户管理</template>
        </el-menu-item>
        <el-menu-item index="/admin/orders">
          <el-icon><List /></el-icon>
          <template #title>订单管理</template>
        </el-menu-item>
        <el-menu-item index="/admin/notifications">
          <el-icon><ChatDotRound /></el-icon>
          <template #title>系统通知</template>
        </el-menu-item>
      </el-menu>
    </aside>

    <!-- Main Content -->
    <div class="admin-main">
      <div class="admin-header">
        <div class="header-left">
          <el-button link class="collapse-btn" @click="isCollapsed = !isCollapsed">
            <span class="collapse-icon">&#9776;</span>
          </el-button>
          <span class="admin-title">管理后台</span>
        </div>
        <div class="header-right">
          <el-badge :value="notifStore.unreadCount" :hidden="!notifStore.unreadCount" class="header-item">
            <el-button class="header-icon-btn" link @click="notifVisible = true">
              <el-icon :size="20"><Bell /></el-icon>
            </el-button>
          </el-badge>

          <!-- Admin User Dropdown -->
          <el-dropdown trigger="click" @command="handleAdminCommand">
            <span class="admin-user-trigger">
              <el-icon :size="18"><User /></el-icon>
              <span class="admin-username">{{ authStore.user?.username || '管理员' }}</span>
              <el-icon :size="14"><ArrowDown /></el-icon>
            </span>
            <template #dropdown>
              <el-dropdown-menu>
                <el-dropdown-item command="home">
                  <el-icon><Back /></el-icon> 返回前台
                </el-dropdown-item>
                <el-dropdown-item command="/admin">
                  <el-icon><Setting /></el-icon> 系统设置
                </el-dropdown-item>
                <el-dropdown-item command="logout" divided>
                  <el-icon><SwitchButton /></el-icon> 退出登录
                </el-dropdown-item>
              </el-dropdown-menu>
            </template>
          </el-dropdown>
        </div>
      </div>
      <div class="admin-content">
        <RouterView />
      </div>
    </div>

    <!-- Notifications Drawer -->
    <NotificationPanel v-model:visible="notifVisible" />
  </div>
</template>

<style scoped>
.admin-layout {
  display: flex;
  min-height: 100vh;
  background: #f0f2f5;
}

/* Sidebar */
.admin-sidebar {
  width: 220px;
  background: #1a1f2e;
  display: flex;
  flex-direction: column;
  flex-shrink: 0;
  transition: width 0.3s;
}

.admin-sidebar.collapsed {
  width: 64px;
}

.sidebar-header {
  height: 60px;
  display: flex;
  align-items: center;
  justify-content: center;
  border-bottom: 1px solid rgba(255, 255, 255, 0.08);
}

.sidebar-logo {
  font-size: 20px;
  font-weight: 800;
  color: #52b878;
  letter-spacing: 3px;
}

.sidebar-logo-short {
  font-size: 22px;
  font-weight: 800;
  color: #52b878;
}

.sidebar-menu {
  flex: 1;
  border-right: none;
  overflow-y: auto;
}

.sidebar-menu :deep(.el-menu-item) {
  height: 48px;
  line-height: 48px;
  font-size: 14px;
}

.sidebar-menu :deep(.el-menu-item.is-active) {
  background: rgba(82, 184, 120, 0.2) !important;
  border-right: 3px solid #52b878;
}

.sidebar-menu :deep(.el-menu-item:hover) {
  background: rgba(255, 255, 255, 0.06) !important;
}

/* Main area */
.admin-main {
  flex: 1;
  display: flex;
  flex-direction: column;
  min-width: 0;
}

.admin-header {
  height: 56px;
  background: #fff;
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 0 24px;
  box-shadow: 0 1px 4px rgba(0, 0, 0, 0.06);
  flex-shrink: 0;
}

.header-left {
  display: flex;
  align-items: center;
  gap: 12px;
}

.header-right {
  display: flex;
  align-items: center;
  gap: 16px;
}

.header-item {
  display: flex;
  align-items: center;
}

.header-icon-btn {
  color: #999;
  padding: 6px;
}

.header-icon-btn:hover {
  color: #1a7a44;
}

.collapse-btn {
  font-size: 20px;
  color: #666;
  padding: 4px;
}

.collapse-icon {
  display: inline-block;
  font-size: 18px;
}

.admin-title {
  font-size: 16px;
  font-weight: 600;
  color: #333;
}

/* Admin User Dropdown */
.admin-user-trigger {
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

.admin-user-trigger:hover {
  background: #f5f2ed;
  color: #1a7a44;
}

.admin-username {
  max-width: 100px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

:deep(.el-button--primary) {
  --el-button-bg-color: #1a7a44;
  --el-button-border-color: #1a7a44;
  --el-button-hover-bg-color: #219a52;
  --el-button-hover-border-color: #219a52;
}

.header-item :deep(.el-badge__content) {
  background: #e74c3c;
}

.admin-content {
  flex: 1;
  padding: 24px;
  overflow-y: auto;
}
</style>