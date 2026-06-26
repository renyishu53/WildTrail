<script setup lang="ts">
import { ref, computed, onMounted, watch } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { useAuthStore } from '../stores/auth'
import { useCartStore } from '../stores/cart'
import { ElMessage } from 'element-plus'
import { ShoppingCart, ArrowDown, User, List, SwitchButton, Setting } from '@element-plus/icons-vue'

const router = useRouter()
const route = useRoute()
const authStore = useAuthStore()
const cartStore = useCartStore()

const activeIndex = ref('/')

const menuItems = [
  { path: '/routes', label: '路线' },
  { path: '/products', label: '装备' },
  { path: '/secondhand', label: '二手' },
  { path: '/buddy', label: '搭子' },
  { path: '/qa', label: '问答' },
]

watch(
  () => route.path,
  (path) => {
    if (path === '/') {
      activeIndex.value = '/'
    } else {
      const matched = menuItems.find((item) => path.startsWith(item.path))
      activeIndex.value = matched ? matched.path : '/'
    }
  },
  { immediate: true }
)

function handleMenuSelect(index) {
  router.push(index)
}

function goToCart() {
  router.push('/cart')
}

async function handleLogout() {
  await authStore.logout()
  ElMessage.success('已退出登录')
  router.push('/')
}

function goTo(path) {
  router.push(path)
}

// 管理员菜单命令
function handleAdminCommand(cmd) {
  if (cmd === 'logout') handleLogout()
  else if (cmd === 'admin') goTo('/admin')
  else goTo(cmd)
}

onMounted(() => {
  const isAuthPage = route.path === '/login' || route.path === '/register'
  if (!isAuthPage && authStore.isLoggedIn && !authStore.isAdmin) {
    cartStore.fetchCart()
  }
})
</script>

<template>
  <header class="app-header">
    <div class="header-inner">
      <div class="logo" @click="goTo('/')">
        <span class="logo-text">山野智行</span>
      </div>

      <el-menu
        :default-active="activeIndex"
        mode="horizontal"
        class="nav-menu"
        @select="handleMenuSelect"
        :ellipsis="false"
      >
        <el-menu-item v-for="item in menuItems" :key="item.path" :index="item.path">
          {{ item.label }}
        </el-menu-item>
      </el-menu>

      <div class="header-right">
        <template v-if="authStore.isLoggedIn">
          <el-badge :value="cartStore.totalCount" :hidden="!cartStore.totalCount" class="cart-badge">
            <el-button link class="cart-btn" @click="goToCart">
              <el-icon :size="22"><ShoppingCart /></el-icon>
            </el-button>
          </el-badge>

          <el-dropdown trigger="click" @command="handleAdminCommand">
            <span class="user-dropdown">
              {{ authStore.user?.username || '用户' }}
              <el-icon><ArrowDown /></el-icon>
            </span>
            <template #dropdown>
              <el-dropdown-menu>
                <el-dropdown-item command="/profile">
                  <el-icon><User /></el-icon> 个人中心
                </el-dropdown-item>
                <el-dropdown-item command="/orders">
                  <el-icon><List /></el-icon> 我的订单
                </el-dropdown-item>
                <el-dropdown-item v-if="authStore.isAdmin" command="admin" divided>
                  <el-icon><Setting /></el-icon> 管理后台
                </el-dropdown-item>
                <el-dropdown-item command="logout" :divided="!authStore.isAdmin">
                  <el-icon><SwitchButton /></el-icon> 退出登录
                </el-dropdown-item>
              </el-dropdown-menu>
            </template>
          </el-dropdown>
        </template>

        <template v-else>
          <el-button type="primary" size="small" @click="goTo('/login')">登录</el-button>
          <el-button size="small" @click="goTo('/register')">注册</el-button>
        </template>
      </div>
    </div>
  </header>
</template>

<style scoped>
.app-header {
  position: fixed;
  top: 0;
  left: 0;
  right: 0;
  z-index: 1000;
  background: var(--white);
  box-shadow: 0 1px 12px rgba(93, 64, 55, 0.06);
  height: 60px;
  border-bottom: 1px solid var(--cream-dark);
}

.header-inner {
  max-width: 1200px;
  margin: 0 auto;
  display: flex;
  align-items: center;
  height: 100%;
  padding: 0 20px;
}

.logo {
  cursor: pointer;
  flex-shrink: 0;
  margin-right: 30px;
  display: flex;
  align-items: center;
  gap: 8px;
}

.logo-text {
  font-size: 22px;
  font-weight: 800;
  color: var(--green-600);
  letter-spacing: 3px;
  text-shadow: 0 1px 2px rgba(26, 122, 68, 0.15);
}

.nav-menu {
  flex: 1;
  border-bottom: none !important;
  background: transparent;
}

.nav-menu :deep(.el-menu-item) {
  font-size: 15px;
  height: 60px;
  line-height: 60px;
  color: var(--text-light);
  font-weight: 500;
}

.nav-menu :deep(.el-menu-item.is-active) {
  color: var(--green-600);
  font-weight: 700;
  border-bottom: 3px solid var(--green-600) !important;
}

.nav-menu :deep(.el-menu-item:hover) {
  color: var(--green-600);
  background: var(--green-100) !important;
}

.header-right {
  display: flex;
  align-items: center;
  gap: 12px;
  flex-shrink: 0;
}

.cart-badge {
  margin-right: 4px;
}

.cart-btn {
  font-size: 20px;
  color: var(--text);
}

.cart-btn:hover {
  color: var(--green-600);
}

.user-dropdown {
  cursor: pointer;
  display: flex;
  align-items: center;
  gap: 4px;
  font-size: 14px;
  color: var(--text);
  white-space: nowrap;
  padding: 4px 8px;
  border-radius: 6px;
}

.user-dropdown:hover {
  background: var(--green-100);
  color: var(--green-600);
}

:deep(.el-button--primary) {
  --el-button-bg-color: var(--green-600);
  --el-button-border-color: var(--green-600);
  --el-button-hover-bg-color: var(--green-500);
  --el-button-hover-border-color: var(--green-500);
}
</style>
