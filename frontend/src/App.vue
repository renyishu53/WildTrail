<script setup lang="ts">
import { computed, onMounted } from 'vue'
import { useRoute } from 'vue-router'
import { useAuthStore } from './stores/auth'
import AdminLayout from './layouts/AdminLayout.vue'
import UserLayout from './layouts/UserLayout.vue'

const route = useRoute()
const authStore = useAuthStore()
const isAdmin = computed<boolean>(() => route.path.startsWith('/admin'))

onMounted(async () => {
  if (authStore.isLoggedIn) {
    await authStore.restoreSession()
  }
})
</script>

<template>
  <AdminLayout v-if="isAdmin" />
  <UserLayout v-else />
</template>

<style>
:root {
  --green-700: #145a32;
  --green-600: #1a7a44;
  --green-500: #219a52;
  --green-300: #7dcea0;
  --green-100: #e8f5e9;
  --orange: #e67e22;
  --orange-light: #fad7a0;
  --brown: #5d4037;
  --brown-light: #8d6e63;
  --cream: #f5f2ed;
  --cream-dark: #e8e0d5;
  --stone: #78716c;
  --text: #3e3232;
  --text-light: #78716c;
  --white: #ffffff;
  --shadow: 0 2px 16px rgba(93, 64, 55, 0.08);
  --shadow-hover: 0 6px 24px rgba(93, 64, 55, 0.14);
  --radius: 10px;
}

* { margin: 0; padding: 0; box-sizing: border-box; }

body {
  font-family: 'Microsoft YaHei', 'PingFang SC', sans-serif;
  background: var(--cream);
  color: var(--text);
  background-image:
    radial-gradient(ellipse at 20% 10%, rgba(26, 122, 68, 0.03) 0%, transparent 60%),
    radial-gradient(ellipse at 80% 90%, rgba(230, 126, 34, 0.04) 0%, transparent 60%);
  background-attachment: fixed;
}

a { text-decoration: none; color: inherit; }

/* ─── Element Plus 主题覆写：森林绿替代默认蓝 ─── */
:root {
  --el-color-primary: #1a7a44;
  --el-color-primary-light-3: #52b878;
  --el-color-primary-light-5: #7dcea0;
  --el-color-primary-light-7: #a3d9b8;
  --el-color-primary-light-8: #c8e6d0;
  --el-color-primary-light-9: #e8f5e9;
  --el-color-primary-dark-2: #145a32;
  --el-color-success: #1a7a44;
  --el-color-warning: #e67e22;
  --el-color-danger: #c0392b;
  --el-menu-active-color: #1a7a44;
  --el-menu-hover-bg-color: #e8f5e9;
}

/* 链接颜色 */
.el-link.el-link--primary {
  --el-link-text-color: var(--green-600);
  --el-link-hover-text-color: var(--green-500);
}
</style>
