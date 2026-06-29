<script setup lang="ts">
import { ref, watch, onMounted, onUnmounted } from 'vue'
import { useRouter } from 'vue-router'
import { useNotificationStore } from '../stores/notifications'
import { Bell, Check } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import { getQADetail } from '../api/modules/qa'

const props = defineProps({
  visible: { type: Boolean, default: false },
})
const emit = defineEmits(['update:visible'])

const router = useRouter()
const store = useNotificationStore()
const drawerVisible = ref(false)
const now = ref(Date.now())
let timer: ReturnType<typeof setInterval> | null = null

onMounted(() => {
  timer = setInterval(() => { now.value = Date.now() }, 30000)
})

onUnmounted(() => {
  if (timer) clearInterval(timer)
})

watch(() => props.visible, (val) => {
  drawerVisible.value = val
  if (val) store.fetchList()
})

watch(drawerVisible, (val) => {
  emit('update:visible', val)
})

function enumValue(value: unknown): string {
  return String(value || '').toLowerCase()
}

function getTypeLabel(type: string): string {
  const map: Record<string, string> = {
    reply: '回复',
    like: '点赞',
    favorite: '收藏',
    buddy_join: '搭子加入',
    order_status: '订单状态',
    order_new: '新订单',
    order_payment: '订单支付',
    secondhand_new: '二手上架',
    secondhand_apply: '二手申请',
    shipping: '发货通知',
    post_review: '内容审核',
    secondhand_review: '二手审核',
    buddy_application: '搭子申请',
    admin_order_status: '订单提醒',
    admin_post_review: '内容待审',
    admin_secondhand_review: '二手待审',
    post_like: '内容点赞',
    post_favorite: '内容收藏',
    post_comment: '内容评论',
    private_message: '私信',
  }
  return map[enumValue(type)] || '通知'
}

function getTimeStr(dateStr: string): string {
  if (!dateStr) return ''
  const d = new Date(dateStr)
  if (isNaN(d.getTime())) return ''
  const diff = now.value - d.getTime()
  if (diff < 60000) return '刚刚'
  if (diff < 3600000) return `${Math.floor(diff / 60000)}分钟前`
  if (diff < 86400000) return `${Math.floor(diff / 3600000)}小时前`
  return d.toLocaleDateString('zh-CN')
}

function getBeijingTimeStr(dateStr: string): string {
  if (!dateStr) return ''
  const d = new Date(dateStr)
  if (isNaN(d.getTime())) return ''
  return d.toLocaleString('zh-CN', { timeZone: 'Asia/Shanghai', hour12: false })
}

function targetPath(item: Record<string, unknown>): string {
  const type = enumValue(item.type)
  const targetType = enumValue(item.target_type)
  const targetId = item.target_id

  if (type === 'admin_post_review' || type === 'admin_secondhand_review') return '/admin/review'
  if (type === 'admin_order_status') return '/admin/orders'
  if (type === 'private_message' && targetType === 'user' && targetId) return `/messages/${targetId}`
  if (type.startsWith('order_') || type === 'shipping') return '/orders'
  if (type === 'post_review' && targetType === 'qa') return '/profile?tab=qa'
  if (type === 'buddy_application' && targetType === 'buddy') {
    const title = String(item.title || '')
    const content = String(item.content || '')
    if (title.includes('新的搭子申请') || content.includes('前往个人中心处理')) return '/profile?tab=buddies'
  }
  if (!targetId) return ''

  if (targetType === 'route') return `/routes/${targetId}`
  if (targetType === 'qa') return `/qa/${targetId}`
  if (targetType === 'buddy' || type === 'buddy_application' || type === 'buddy_join') return `/buddy/${targetId}`
  if (targetType === 'secondhand') return `/secondhand/${targetId}`
  if (targetType === 'product') return `/products/${targetId}`
  return ''
}

async function handleNotificationClick(item: Record<string, unknown>) {
  await store.readOne(item.id as number)
  const path = targetPath(item)
  if (path) {
    if (enumValue(item.target_type) === 'qa' && path.startsWith('/qa/')) {
      try {
        const res = await getQADetail(item.target_id as number | string)
        const qaId = res.data?.data?.id
        if (qaId) {
          drawerVisible.value = false
          router.push(`/qa/${qaId}`)
          return
        }
      } catch {
        ElMessage.warning('内容不存在或已被删除')
        return
      }
    }
    drawerVisible.value = false
    router.push(path)
  }
}
</script>

<template>
  <el-drawer v-model="drawerVisible" title="消息通知" direction="rtl" size="400px" :with-header="true">
    <template #header>
      <div class="drawer-header">
        <span class="drawer-title">
          <el-icon><Bell /></el-icon> 消息通知
        </span>
        <el-button v-if="store.list.length" link type="primary" size="small" @click="store.readAll()">
          <el-icon><Check /></el-icon> 全部已读
        </el-button>
      </div>
    </template>

    <div v-loading="store.loading" class="notification-list">
      <template v-if="store.list.length">
        <button
          v-for="item in store.list"
          :key="item.id"
          type="button"
          :class="['notification-item', { unread: !item.is_read }]"
          @click="handleNotificationClick(item)"
        >
          <span v-if="!item.is_read" class="notif-dot"></span>
          <span class="notif-content">
            <span class="notif-type">{{ getTypeLabel(item.type) }}</span>
            <strong class="notif-title">{{ item.title }}</strong>
            <span class="notif-text">{{ item.content }}</span>
            <span class="notif-time" :title="getBeijingTimeStr(item.created_at)">{{ getTimeStr(item.created_at) }}</span>
          </span>
        </button>
      </template>
      <el-empty v-else description="暂无消息" :image-size="80" />
    </div>
  </el-drawer>
</template>

<style scoped>
.drawer-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  width: 100%;
}

.drawer-title {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 16px;
  font-weight: 600;
}

.notification-list {
  min-height: 200px;
}

.notification-item {
  display: flex;
  align-items: flex-start;
  gap: 12px;
  width: 100%;
  padding: 14px 16px;
  cursor: pointer;
  border: 0;
  border-bottom: 1px solid #f0f0f0;
  background: #fff;
  text-align: left;
  transition: background 0.2s;
}

.notification-item:hover {
  background: #fafafa;
}

.notification-item.unread {
  background: #f0f9f4;
}

.notif-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: #e74c3c;
  margin-top: 7px;
  flex-shrink: 0;
}

.notif-content {
  display: grid;
  gap: 4px;
  flex: 1;
  min-width: 0;
}

.notif-type {
  font-size: 12px;
  color: #1a7a44;
}

.notif-title {
  font-size: 14px;
  color: #222;
  font-weight: 600;
}

.notif-text {
  font-size: 14px;
  color: #555;
  line-height: 1.5;
  display: -webkit-box;
  overflow: hidden;
  text-overflow: ellipsis;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
}

.notif-time {
  font-size: 12px;
  color: #999;
}
</style>
