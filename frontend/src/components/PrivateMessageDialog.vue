<script setup lang="ts">
import { computed, nextTick, ref, watch } from 'vue'
import { ElMessage } from 'element-plus'
import { User } from '@element-plus/icons-vue'
import { getPrivateThread, sendPrivateMessage, type PrivateMessage } from '../api/modules/messages'
import { useAuthStore } from '../stores/auth'

const props = defineProps<{
  modelValue: boolean
  targetUser: {
    user_id?: number | string
    id?: number | string
    username?: string
    avatar?: string
  } | null
}>()

const emit = defineEmits<{
  (event: 'update:modelValue', value: boolean): void
}>()

const authStore = useAuthStore()
const loading = ref(false)
const sending = ref(false)
const text = ref('')
const messages = ref<PrivateMessage[]>([])
const scrollRef = ref<HTMLElement | null>(null)

const visible = computed({
  get: () => props.modelValue,
  set: (value: boolean) => emit('update:modelValue', value),
})

const targetId = computed(() => Number(props.targetUser?.user_id || props.targetUser?.id || 0))
const targetName = computed(() => props.targetUser?.username || '用户')

async function scrollToBottom() {
  await nextTick()
  if (scrollRef.value) scrollRef.value.scrollTop = scrollRef.value.scrollHeight
}

async function fetchThread() {
  if (!visible.value || !targetId.value) return
  loading.value = true
  try {
    const res = await getPrivateThread(targetId.value)
    messages.value = res.data?.data?.messages || []
    await scrollToBottom()
  } catch (e: any) {
    ElMessage.error(e.response?.data?.msg || e.message || '加载私信失败')
  } finally {
    loading.value = false
  }
}

async function handleSend() {
  const content = text.value.trim()
  if (!content) {
    ElMessage.warning('请输入私信内容')
    return
  }
  if (!targetId.value) return

  sending.value = true
  try {
    const res = await sendPrivateMessage(targetId.value, content)
    messages.value.push(res.data.data)
    text.value = ''
    await scrollToBottom()
  } catch (e: any) {
    ElMessage.error(e.response?.data?.msg || e.message || '发送失败')
  } finally {
    sending.value = false
  }
}

watch(() => [visible.value, targetId.value], fetchThread)
</script>

<template>
  <el-dialog v-model="visible" :title="`私信 ${targetName}`" width="540px" destroy-on-close class="private-message-dialog">
    <div ref="scrollRef" v-loading="loading" class="message-list">
      <div
        v-for="item in messages"
        :key="item.id"
        :class="['message-item', { mine: item.sender_id === authStore.user?.id }]"
      >
        <el-avatar v-if="item.sender_id !== authStore.user?.id" class="message-avatar" :size="36" :src="props.targetUser?.avatar || ''">
          <el-icon><User /></el-icon>
        </el-avatar>
        <div class="message-main">
          <span class="message-time">{{ item.created_at || '' }}</span>
          <div class="message-bubble">{{ item.content }}</div>
        </div>
      </div>
      <el-empty v-if="!loading && messages.length === 0" description="暂无私信" />
    </div>

    <div class="message-compose">
      <el-avatar :size="34" :src="props.targetUser?.avatar || ''">
        <el-icon><User /></el-icon>
      </el-avatar>
      <el-input
        v-model="text"
        type="textarea"
        :rows="2"
        maxlength="800"
        show-word-limit
        placeholder="输入想说的话..."
        @keydown.ctrl.enter="handleSend"
      />
    </div>

    <template #footer>
      <el-button @click="visible = false">关闭</el-button>
      <el-button type="primary" :loading="sending" @click="handleSend">发送</el-button>
    </template>
  </el-dialog>
</template>

<style scoped>
.message-list {
  max-height: 430px;
  min-height: 320px;
  overflow: auto;
  padding: 16px 14px;
  background: #f1f2f5;
  border-radius: 8px;
}

.message-item {
  display: flex;
  align-items: flex-start;
  gap: 4px;
  margin: 14px 0;
}

.message-item.mine {
  justify-content: flex-end;
}

.message-main {
  display: grid;
  gap: 4px;
}

.message-item.mine .message-main {
  justify-items: end;
}

.message-avatar {
  margin-right: 8px;
  flex: 0 0 auto;
}

.message-bubble {
  max-width: min(78%, 360px);
  padding: 10px 14px;
  border-radius: 6px;
  background: #fff;
  color: #333;
  line-height: 1.55;
  white-space: pre-wrap;
  word-break: break-word;
  font-size: 15px;
}

.message-item.mine .message-bubble {
  background: #2f6ff2;
  color: #fff;
}

.message-time {
  color: #777;
  font-size: 12px;
}

.message-compose {
  display: flex;
  align-items: flex-start;
  gap: 10px;
  margin-top: 14px;
}
</style>
