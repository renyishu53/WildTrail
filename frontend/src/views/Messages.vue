<script setup lang="ts">
import { computed, nextTick, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { ArrowLeft, ChatDotRound, Picture, Plus, User } from '@element-plus/icons-vue'
import {
  getPrivateConversations,
  getPrivateThread,
  sendPrivateMessage,
  type PrivateConversation,
  type PrivateMessage,
} from '../api/modules/messages'
import { useAuthStore } from '../stores/auth'

const route = useRoute()
const router = useRouter()
const authStore = useAuthStore()

const loadingConversations = ref(false)
const loadingThread = ref(false)
const sending = ref(false)
const conversations = ref<PrivateConversation[]>([])
const messages = ref<PrivateMessage[]>([])
const activeUser = ref<PrivateConversation | null>(null)
const text = ref('')
const messageListRef = ref<HTMLElement | null>(null)

const routeUserId = computed(() => {
  const id = route.params.userId
  return Number(Array.isArray(id) ? id[0] : id || 0)
})

function displayDate(item: PrivateConversation): string {
  const raw = item.last_at || item.last_time || ''
  const date = new Date(raw)
  if (Number.isNaN(date.getTime())) return item.last_time || ''
  const now = new Date()
  if (date.toDateString() === now.toDateString()) return date.toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit' })
  return date.toLocaleDateString('zh-CN', { month: '2-digit', day: '2-digit' })
}

async function scrollToBottom() {
  await nextTick()
  if (messageListRef.value) messageListRef.value.scrollTop = messageListRef.value.scrollHeight
}

async function fetchConversations() {
  loadingConversations.value = true
  try {
    const res = await getPrivateConversations()
    conversations.value = res.data?.data || []
  } catch (e: any) {
    ElMessage.error(e.response?.data?.msg || e.message || '加载私信列表失败')
  } finally {
    loadingConversations.value = false
  }
}

async function openThread(user: PrivateConversation) {
  if (!user.user_id) return
  activeUser.value = user
  if (routeUserId.value !== Number(user.user_id)) {
    router.replace(`/messages/${user.user_id}`)
    return
  }
  await fetchThread(user.user_id)
}

async function fetchThread(userId: number) {
  loadingThread.value = true
  try {
    const res = await getPrivateThread(userId)
    const data = res.data?.data
    activeUser.value = {
      user_id: data.user.user_id,
      username: data.user.username,
      avatar: data.user.avatar,
    }
    messages.value = data.messages || []
    await scrollToBottom()
    fetchConversations()
  } catch (e: any) {
    ElMessage.error(e.response?.data?.msg || e.message || '加载对话失败')
  } finally {
    loadingThread.value = false
  }
}

async function handleSend() {
  const content = text.value.trim()
  if (!content || !activeUser.value?.user_id) return

  sending.value = true
  try {
    const res = await sendPrivateMessage(activeUser.value.user_id, content)
    messages.value.push(res.data.data)
    text.value = ''
    await scrollToBottom()
    fetchConversations()
  } catch (e: any) {
    ElMessage.error(e.response?.data?.msg || e.message || '发送失败')
  } finally {
    sending.value = false
  }
}

watch(
  () => routeUserId.value,
  async (id) => {
    if (id) await fetchThread(id)
  },
)

onMounted(async () => {
  await fetchConversations()
  if (routeUserId.value) {
    await fetchThread(routeUserId.value)
  } else if (conversations.value[0]) {
    activeUser.value = conversations.value[0]
    await fetchThread(conversations.value[0].user_id)
  }
})
</script>

<template>
  <div class="messages-page">
    <aside class="conversation-panel">
      <div class="conversation-header">
        <el-button link @click="router.back()">
          <el-icon><ArrowLeft /></el-icon>
        </el-button>
        <h2>频道私信</h2>
      </div>

      <div v-loading="loadingConversations" class="conversation-list">
        <button
          v-for="item in conversations"
          :key="item.user_id"
          type="button"
          :class="['conversation-item', { active: activeUser?.user_id === item.user_id }]"
          @click="openThread(item)"
        >
          <el-avatar :size="52" :src="item.avatar || ''">
            <el-icon><User /></el-icon>
          </el-avatar>
          <span class="conversation-main">
            <strong>{{ item.username || '用户' }}</strong>
            <span>{{ item.last_message || '暂无消息' }}</span>
          </span>
          <span class="conversation-side">
            <span>{{ displayDate(item) }}</span>
            <em v-if="item.unread_count">{{ item.unread_count }}</em>
          </span>
        </button>
        <el-empty v-if="!loadingConversations && conversations.length === 0" description="暂无私信" />
      </div>
    </aside>

    <section class="thread-panel">
      <template v-if="activeUser">
        <header class="thread-header">
          <el-avatar :size="42" :src="activeUser.avatar || ''">
            <el-icon><User /></el-icon>
          </el-avatar>
          <div>
            <h3>{{ activeUser.username || '用户' }}</h3>
            <span>私信对话</span>
          </div>
        </header>

        <div ref="messageListRef" v-loading="loadingThread" class="thread-list">
          <div
            v-for="item in messages"
            :key="item.id"
            :class="['thread-message', { mine: item.sender_id === authStore.user?.id }]"
          >
            <el-avatar v-if="item.sender_id !== authStore.user?.id" :size="38" :src="activeUser.avatar || ''">
              <el-icon><User /></el-icon>
            </el-avatar>
            <div class="thread-message-main">
              <span class="thread-time">{{ item.created_at || '' }}</span>
              <p>{{ item.content }}</p>
            </div>
          </div>
          <el-empty v-if="!loadingThread && messages.length === 0" description="还没有消息" />
        </div>

        <footer class="thread-compose">
          <el-input
            v-model="text"
            type="textarea"
            :rows="2"
            maxlength="800"
            show-word-limit
            placeholder="和对方聊聊..."
            @keydown.ctrl.enter="handleSend"
          />
          <div class="compose-actions">
            <el-button circle plain>
              <el-icon><Picture /></el-icon>
            </el-button>
            <el-button circle plain>
              <el-icon><Plus /></el-icon>
            </el-button>
            <el-button type="primary" :loading="sending" @click="handleSend">发送</el-button>
          </div>
        </footer>
      </template>

      <el-empty v-else description="选择一个会话开始聊天">
        <template #image>
          <el-icon class="empty-icon"><ChatDotRound /></el-icon>
        </template>
      </el-empty>
    </section>
  </div>
</template>

<style scoped>
.messages-page {
  display: grid;
  grid-template-columns: minmax(280px, 360px) minmax(0, 1fr);
  min-height: calc(100vh - 116px);
  background: #fff;
  border: 1px solid #eceef2;
  border-radius: 8px;
  overflow: hidden;
}

.conversation-panel {
  border-right: 1px solid #eceef2;
  background: #fff;
}

.conversation-header {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 20px 18px 12px;
}

.conversation-header h2 {
  margin: 0;
  font-size: 22px;
  color: #111;
}

.conversation-list {
  padding: 8px 10px 18px;
}

.conversation-item {
  display: grid;
  grid-template-columns: 52px minmax(0, 1fr) auto;
  gap: 12px;
  align-items: center;
  width: 100%;
  padding: 12px;
  border: 0;
  border-radius: 6px;
  background: transparent;
  text-align: left;
  cursor: pointer;
}

.conversation-item:hover,
.conversation-item.active {
  background: #f3f3f3;
}

.conversation-main {
  display: grid;
  gap: 4px;
  min-width: 0;
}

.conversation-main strong {
  color: #222;
}

.conversation-main span,
.conversation-side {
  color: #888;
  font-size: 13px;
}

.conversation-main span {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.conversation-side {
  display: grid;
  justify-items: end;
  gap: 6px;
}

.conversation-side em {
  min-width: 18px;
  height: 18px;
  padding: 0 5px;
  border-radius: 999px;
  background: #e74c3c;
  color: #fff;
  font-style: normal;
  text-align: center;
  line-height: 18px;
}

.thread-panel {
  display: grid;
  grid-template-rows: auto minmax(0, 1fr) auto;
  min-width: 0;
  background: #f1f2f5;
}

.thread-header {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 16px 20px;
  background: #fff;
  border-bottom: 1px solid #eceef2;
}

.thread-header h3 {
  margin: 0;
  color: #222;
}

.thread-header span {
  color: #888;
  font-size: 13px;
}

.thread-list {
  overflow: auto;
  padding: 24px 22px;
}

.thread-message {
  display: flex;
  align-items: flex-start;
  gap: 10px;
  margin-bottom: 22px;
}

.thread-message.mine {
  justify-content: flex-end;
}

.thread-message-main {
  display: grid;
  gap: 5px;
}

.thread-message.mine .thread-message-main {
  justify-items: end;
}

.thread-time {
  color: #777;
  font-size: 12px;
}

.thread-message p {
  max-width: min(520px, 72vw);
  margin: 0;
  padding: 10px 14px;
  border-radius: 6px;
  background: #fff;
  color: #222;
  line-height: 1.6;
  white-space: pre-wrap;
  word-break: break-word;
}

.thread-message.mine p {
  background: #2f6ff2;
  color: #fff;
}

.thread-compose {
  display: grid;
  gap: 10px;
  padding: 14px 16px;
  background: #fff;
  border-top: 1px solid #eceef2;
}

.compose-actions {
  display: flex;
  justify-content: flex-end;
  gap: 10px;
}

.empty-icon {
  font-size: 60px;
  color: #c7ccd4;
}

@media (max-width: 820px) {
  .messages-page {
    grid-template-columns: 1fr;
  }

  .conversation-panel {
    border-right: 0;
    border-bottom: 1px solid #eceef2;
  }
}
</style>
