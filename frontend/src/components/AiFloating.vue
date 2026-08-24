<script setup lang="ts">
import { nextTick, onUnmounted, ref, watch } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { chat, clearHistory, deleteHistoryItem, getHistory, getHistoryDetail } from '../api/modules/ai'
import { getToken, getUser } from '../utils'

const props = defineProps({
  modelValue: { type: Boolean, default: false },
})
const emit = defineEmits(['update:modelValue'])

interface ChatMessage {
  id?: number
  role: 'user' | 'assistant'
  content: string
  created_at?: string
}

interface Conversation {
  id: number
  title: string
  last_message?: string
  created_at?: string
  updated_at?: string
  isLocal?: boolean
}

const visible = ref(false)
const messages = ref<ChatMessage[]>([])
const conversations = ref<Conversation[]>([])
const activeConversationId = ref<number | null>(null)
const inputText = ref('')
const isTyping = ref(false)
const isLoadingHistory = ref(false)
const chatContainer = ref<HTMLElement | null>(null)
const stickToBottom = ref(true)
const toolStatus = ref('')          // 当前正在执行的工具（前端展示名）
const usedTools = ref<string[]>([]) // 本次回答已调用的工具列表
let eventSource: EventSource | null = null

watch(() => props.modelValue, async (val) => {
  visible.value = val
  if (val) {
    await loadConversations()
    nextTick(() => scrollToBottom())
  }
})

watch(visible, (val) => {
  emit('update:modelValue', val)
})

onUnmounted(() => {
  closeEventSource()
})

function localKey() {
  const user = getUser()
  return `shanye_ai_history_${user?.id || 'anonymous'}`
}

function readLocalHistory(): { conversations: Conversation[]; messages: Record<string, ChatMessage[]> } {
  try {
    const raw = localStorage.getItem(localKey())
    if (!raw) return { conversations: [], messages: {} }
    const data = JSON.parse(raw)
    return {
      conversations: Array.isArray(data.conversations) ? data.conversations : [],
      messages: data.messages && typeof data.messages === 'object' ? data.messages : {},
    }
  } catch {
    return { conversations: [], messages: {} }
  }
}

function writeLocalHistory(nextConversations = conversations.value, nextMessages?: ChatMessage[]) {
  const current = readLocalHistory()
  const messageMap = { ...current.messages }
  if (activeConversationId.value && nextMessages) {
    messageMap[String(activeConversationId.value)] = nextMessages
  }
  localStorage.setItem(localKey(), JSON.stringify({
    conversations: nextConversations.slice(0, 50),
    messages: messageMap,
  }))
}

function upsertConversation(conversation: Conversation) {
  const index = conversations.value.findIndex((item) => item.id === conversation.id)
  if (index >= 0) {
    conversations.value[index] = { ...conversations.value[index], ...conversation }
  } else {
    conversations.value.unshift(conversation)
  }
  writeLocalHistory()
}

function hasToken() {
  return Boolean(getToken())
}

function closeEventSource() {
  if (eventSource) {
    eventSource.close()
    eventSource = null
  }
}

function closePanel() {
  visible.value = false
  closeEventSource()
  isTyping.value = false
}

function isNearBottom() {
  if (!chatContainer.value) return true
  const gap = chatContainer.value.scrollHeight - chatContainer.value.scrollTop - chatContainer.value.clientHeight
  return gap < 80
}

function handleChatScroll() {
  stickToBottom.value = isNearBottom()
}

function scrollToBottom(force = false) {
  if (!chatContainer.value) return
  if (force || stickToBottom.value) {
    chatContainer.value.scrollTop = chatContainer.value.scrollHeight
  }
}

function formatTime(value?: string) {
  if (!value) return ''
  if (/^\d{4}-\d{2}-\d{2} \d{2}:\d{2}/.test(value)) {
    return value.slice(5, 16)
  }
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return ''
  return `${String(date.getMonth() + 1).padStart(2, '0')}-${String(date.getDate()).padStart(2, '0')} ${String(date.getHours()).padStart(2, '0')}:${String(date.getMinutes()).padStart(2, '0')}`
}

async function loadConversations() {
  const local = readLocalHistory()
  conversations.value = local.conversations

  if (!hasToken()) {
    if (conversations.value.length === 0) {
      activeConversationId.value = null
      messages.value = []
    }
    return
  }

  isLoadingHistory.value = true
  try {
    const res = await getHistory()
    const remote = Array.isArray(res.data?.data) ? res.data.data : []
    const merged = [
      ...remote,
      ...local.conversations.filter((item) => !remote.some((remoteItem: Conversation) => remoteItem.id === item.id)),
    ]
    conversations.value = merged
    writeLocalHistory(merged)

    if (!activeConversationId.value && merged.length > 0 && messages.value.length === 0) {
      await openConversation(merged[0].id)
    }
  } catch (e: any) {
    if (e?.response?.status === 401) {
      ElMessage.warning('登录已过期，请重新登录后同步 AI 历史')
    }
  } finally {
    isLoadingHistory.value = false
  }
}

async function openConversation(conversationId: number) {
  if (isTyping.value) return
  activeConversationId.value = conversationId

  const local = readLocalHistory()
  const localMessages = local.messages[String(conversationId)]
  if (Array.isArray(localMessages)) {
    messages.value = localMessages
  }

  const target = conversations.value.find((item) => item.id === conversationId)
  if (!hasToken() || target?.isLocal) {
    stickToBottom.value = true
    nextTick(() => scrollToBottom(true))
    return
  }

  try {
    const res = await getHistoryDetail(conversationId)
    const data = res.data?.data
    if (Array.isArray(data)) {
      messages.value = data
      writeLocalHistory(conversations.value, messages.value)
    }
  } catch (e: any) {
    if (e?.response?.status !== 401) {
      ElMessage.error('加载历史对话失败，已显示本地缓存')
    }
  } finally {
    stickToBottom.value = true
    nextTick(() => scrollToBottom(true))
  }
}

function startNewConversation() {
  if (isTyping.value) return
  const now = new Date().toISOString()
  const localConversation: Conversation = {
    id: -Date.now(),
    title: '新的对话',
    last_message: '发送第一条消息后保存',
    created_at: now,
    updated_at: now,
    isLocal: true,
  }
  conversations.value = [localConversation, ...conversations.value]
  activeConversationId.value = localConversation.id
  messages.value = []
  inputText.value = ''
  writeLocalHistory(conversations.value, messages.value)
  stickToBottom.value = true
  nextTick(() => scrollToBottom(true))
}

async function removeConversation(conversationId: number) {
  if (isTyping.value) return
  const target = conversations.value.find((item) => item.id === conversationId)
  conversations.value = conversations.value.filter((item) => item.id !== conversationId)
  if (activeConversationId.value === conversationId) {
    activeConversationId.value = null
    messages.value = []
  }
  writeLocalHistory()

  if (!target?.isLocal && conversationId > 0 && hasToken()) {
    try {
      await deleteHistoryItem(conversationId)
    } catch {
      ElMessage.warning('远程删除失败，本地记录已移除')
    }
  }
}

async function removeAllHistory() {
  if (isTyping.value || conversations.value.length === 0) return
  try {
    await ElMessageBox.confirm('确定清空所有 AI 对话历史吗？', '清空历史', {
      confirmButtonText: '清空',
      cancelButtonText: '取消',
      type: 'warning',
    })
    conversations.value = []
    activeConversationId.value = null
    messages.value = []
    localStorage.removeItem(localKey())
    if (hasToken()) {
      await clearHistory()
    }
  } catch {
    // cancel or remote failure
  }
}

function replaceLocalConversation(remote: Conversation) {
  const previousId = activeConversationId.value
  const oldMessages = [...messages.value]
  conversations.value = [
    { ...remote, isLocal: false },
    ...conversations.value.filter((item) => item.id !== previousId && item.id !== remote.id),
  ]
  activeConversationId.value = remote.id
  writeLocalHistory(conversations.value, oldMessages)
}

function updateActiveLocalPreview(text: string) {
  if (!activeConversationId.value) return
  const title = text.length > 28 ? `${text.slice(0, 28)}...` : text
  const now = new Date().toISOString()
  const index = conversations.value.findIndex((item) => item.id === activeConversationId.value)
  if (index >= 0) {
    conversations.value[index] = {
      ...conversations.value[index],
      title: conversations.value[index].title === '新的对话' ? title : conversations.value[index].title,
      last_message: text,
      updated_at: now,
    }
  }
  writeLocalHistory(conversations.value, messages.value)
}

function sendMessage() {
  const text = inputText.value.trim()
  if (!text || isTyping.value) return
  if (!hasToken()) {
    ElMessage.warning('请先登录后使用 AI 助手')
    return
  }

  if (!activeConversationId.value) {
    startNewConversation()
  }

  const realConversationId = activeConversationId.value && activeConversationId.value > 0
    ? activeConversationId.value
    : null

  messages.value.push({ role: 'user', content: text })
  updateActiveLocalPreview(text)
  inputText.value = ''
  stickToBottom.value = true
  nextTick(() => scrollToBottom(true))

  isTyping.value = true
  toolStatus.value = ''
  usedTools.value = []
  const aiMsg: ChatMessage = { role: 'assistant', content: '' }
  messages.value.push(aiMsg)
  writeLocalHistory(conversations.value, messages.value)

  closeEventSource()
  eventSource = new EventSource(chat(text, realConversationId))

  eventSource.onmessage = (event) => {
    try {
      const data = JSON.parse(event.data)
      if (data.conversation) {
        replaceLocalConversation(data.conversation)
      }
      if (data.tool) {
        // 工具调用状态事件（实时天气/地图/公告/救援等）
        if (data.status === 'running') {
          toolStatus.value = data.label || data.tool
        } else if (data.status === 'done') {
          const label = data.label || data.tool
          if (label && !usedTools.value.includes(label)) {
            usedTools.value.push(label)
          }
          toolStatus.value = ''
        }
      }
      if (data.content) {
        toolStatus.value = ''
        aiMsg.content += data.content
        updateActiveLocalPreview(aiMsg.content)
        writeLocalHistory(conversations.value, messages.value)
        nextTick(() => scrollToBottom())
      }
      if (data.done) {
        closeEventSource()
        isTyping.value = false
        toolStatus.value = ''
        writeLocalHistory(conversations.value, messages.value)
        loadConversations()
        nextTick(() => scrollToBottom())
      }
    } catch {
      aiMsg.content += event.data
      writeLocalHistory(conversations.value, messages.value)
      nextTick(() => scrollToBottom())
    }
  }

  eventSource.onerror = () => {
    closeEventSource()
    isTyping.value = false
    toolStatus.value = ''
    if (!aiMsg.content) {
      aiMsg.content = '抱歉，AI 助手暂时无法响应，请稍后再试。'
    }
    writeLocalHistory(conversations.value, messages.value)
  }
}

function handleKeydown(e: KeyboardEvent) {
  if (e.key === 'Enter' && !e.shiftKey) {
    e.preventDefault()
    sendMessage()
  }
}
</script>

<template>
  <Transition name="chat-panel">
    <div v-if="visible" class="ai-chat-overlay" @click.self="closePanel">
      <section class="ai-chat-panel" @click.stop>
        <aside class="ai-history">
          <div class="history-head">
            <div>
              <p class="eyebrow">Shanye AI</p>
              <h3>对话历史</h3>
            </div>
            <el-button circle size="small" @click="startNewConversation" :disabled="isTyping" title="新对话">
              <el-icon><Plus /></el-icon>
            </el-button>
          </div>

          <div class="history-list">
            <div v-if="isLoadingHistory" class="history-empty">正在加载历史...</div>
            <button
              v-for="item in conversations"
              :key="item.id"
              :class="['history-item', activeConversationId === item.id ? 'is-active' : '', item.isLocal ? 'is-draft' : '']"
              @click="openConversation(item.id)"
            >
              <span class="history-title">{{ item.title || '新的对话' }}</span>
              <span class="history-preview">{{ item.last_message || '继续这次山野计划' }}</span>
              <span class="history-time">{{ item.isLocal ? '本地保存' : formatTime(item.updated_at || item.created_at) }}</span>
              <span class="history-delete" @click.stop="removeConversation(item.id)">
                <el-icon><Delete /></el-icon>
              </span>
            </button>
            <div v-if="!isLoadingHistory && conversations.length === 0" class="history-empty">
              {{ hasToken() ? '还没有历史对话' : '登录后可保存对话历史' }}
            </div>
          </div>

          <button class="clear-history" :disabled="isTyping || conversations.length === 0" @click="removeAllHistory">
            清空历史
          </button>
        </aside>

        <main class="ai-main">
          <header class="ai-panel-header">
            <div class="assistant-mark">
              <span class="mark-core">
                <el-icon><Service /></el-icon>
              </span>
              <div>
                <p>山野智行助手</p>
                <span>{{ isTyping ? '正在整理答案' : '路线、装备、急救都可以问我' }}</span>
              </div>
            </div>
            <el-button circle @click="closePanel">
              <el-icon><Close /></el-icon>
            </el-button>
          </header>

          <div class="ai-chat-body" ref="chatContainer" @scroll="handleChatScroll">
            <div v-if="messages.length === 0" class="ai-empty">
              <div class="empty-icon">
                <el-icon :size="34"><ChatDotSquare /></el-icon>
              </div>
              <h4>准备聊一次出发前的好问题</h4>
              <p>比如“新手周末徒步需要带什么？”或“帮我按体能推荐路线”。</p>
            </div>

            <div
              v-for="(msg, idx) in messages"
              :key="msg.id || idx"
              :class="['ai-message', msg.role === 'user' ? 'ai-user' : 'ai-assistant']"
            >
              <div class="msg-avatar">
                <el-icon v-if="msg.role === 'assistant'"><Service /></el-icon>
                <el-icon v-else><User /></el-icon>
              </div>
              <div class="ai-msg-bubble">
                <div
                  v-if="idx === messages.length - 1 && isTyping && msg.role === 'assistant' && (toolStatus || usedTools.length)"
                  class="tool-status-area"
                >
                  <span v-if="toolStatus" class="tool-status running">
                    <span class="tool-spinner"></span>正在查询实时数据：{{ toolStatus }}
                  </span>
                  <span v-else-if="usedTools.length" class="tool-status done">
                    已核实实时数据：{{ usedTools.join('、') }}
                  </span>
                </div>
                <span v-if="idx === messages.length - 1 && isTyping && msg.role === 'assistant' && !msg.content && !toolStatus" class="typing-dots">
                  <span class="dot"></span><span class="dot"></span><span class="dot"></span>
                </span>
                <template v-else>{{ msg.content }}</template>
              </div>
            </div>
          </div>

          <footer class="ai-input-area">
            <el-input
              v-model="inputText"
              type="textarea"
              :autosize="{ minRows: 1, maxRows: 4 }"
              resize="none"
              placeholder="输入你的户外问题，Enter 发送，Shift + Enter 换行"
              :disabled="isTyping"
              @keydown="handleKeydown"
            />
            <el-button
              class="send-button"
              :disabled="isTyping || !inputText.trim()"
              type="primary"
              circle
              @click="sendMessage"
            >
              <el-icon><Promotion /></el-icon>
            </el-button>
          </footer>
        </main>
      </section>
    </div>
  </Transition>
</template>

<style scoped>
.ai-chat-overlay {
  position: fixed;
  inset: 0;
  z-index: 2000;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 24px;
  background:
    radial-gradient(circle at 78% 12%, rgba(217, 119, 87, 0.18), transparent 30%),
    rgba(20, 20, 19, 0.46);
  backdrop-filter: blur(8px);
}

.ai-chat-panel {
  width: min(960px, 94vw);
  height: min(680px, 86vh);
  display: grid;
  grid-template-columns: 280px minmax(0, 1fr);
  overflow: hidden;
  background: #faf9f5;
  border: 1px solid rgba(232, 230, 220, 0.9);
  border-radius: 24px;
  box-shadow: 0 28px 80px rgba(20, 20, 19, 0.28);
}

.ai-history {
  display: flex;
  flex-direction: column;
  min-width: 0;
  padding: 18px;
  background: #f0eee6;
  border-right: 1px solid #e1ded2;
}

.history-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 14px;
}

.eyebrow {
  margin: 0 0 4px;
  color: #788c5d;
  font-size: 12px;
  font-weight: 700;
  letter-spacing: 0;
}

.history-head h3 {
  margin: 0;
  color: #26241f;
  font-size: 18px;
}

.history-list {
  flex: 1;
  display: flex;
  flex-direction: column;
  gap: 8px;
  min-height: 0;
  overflow-y: auto;
  padding-right: 2px;
}

.history-item {
  position: relative;
  width: 100%;
  min-height: 78px;
  padding: 12px 38px 12px 12px;
  text-align: left;
  color: #3c3a34;
  background: rgba(255, 255, 255, 0.64);
  border: 1px solid transparent;
  border-radius: 14px;
  cursor: pointer;
  transition: transform 0.18s ease, border-color 0.18s ease, background 0.18s ease;
}

.history-item:hover,
.history-item.is-active {
  transform: translateY(-1px);
  background: #fff;
  border-color: #d6d0bf;
}

.history-item.is-draft {
  border-style: dashed;
}

.history-title,
.history-preview,
.history-time {
  display: block;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.history-title {
  font-size: 14px;
  font-weight: 700;
}

.history-preview {
  margin-top: 5px;
  color: #777269;
  font-size: 12px;
}

.history-time {
  margin-top: 8px;
  color: #9b9488;
  font-size: 11px;
}

.history-delete {
  position: absolute;
  top: 12px;
  right: 10px;
  display: inline-flex;
  color: #9b9488;
}

.history-empty {
  padding: 24px 10px;
  color: #8f887d;
  font-size: 13px;
  text-align: center;
}

.clear-history {
  height: 36px;
  margin-top: 12px;
  color: #786f64;
  background: transparent;
  border: 1px solid #d8d2c3;
  border-radius: 10px;
  cursor: pointer;
}

.clear-history:disabled {
  cursor: not-allowed;
  opacity: 0.55;
}

.ai-main {
  display: flex;
  flex-direction: column;
  min-height: 0;
  min-width: 0;
  background:
    linear-gradient(180deg, rgba(255, 255, 255, 0.78), rgba(250, 249, 245, 0.95)),
    #faf9f5;
}

.ai-panel-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 18px 22px;
  border-bottom: 1px solid #ebe7dc;
}

.assistant-mark {
  display: flex;
  align-items: center;
  gap: 12px;
}

.mark-core,
.msg-avatar,
.empty-icon {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex: 0 0 auto;
  color: #fff;
  background: #788c5d;
}

.mark-core {
  width: 44px;
  height: 44px;
  border-radius: 14px;
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.28);
}

.assistant-mark p {
  margin: 0;
  color: #24231f;
  font-size: 16px;
  font-weight: 800;
}

.assistant-mark span {
  color: #777269;
  font-size: 12px;
}

.ai-chat-body {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  overscroll-behavior: contain;
  scrollbar-gutter: stable;
  display: flex;
  flex-direction: column;
  gap: 16px;
  padding: 22px;
}

.ai-empty {
  width: min(420px, 100%);
  margin: auto;
  text-align: center;
  color: #6f695f;
}

.empty-icon {
  width: 72px;
  height: 72px;
  margin: 0 auto 16px;
  border-radius: 24px;
  background: #d97757;
}

.ai-empty h4 {
  margin: 0 0 8px;
  color: #2d2b26;
  font-size: 20px;
}

.ai-empty p {
  margin: 0;
  line-height: 1.7;
}

.ai-message {
  display: flex;
  align-items: flex-start;
  gap: 10px;
  max-width: 82%;
}

.ai-user {
  align-self: flex-end;
  flex-direction: row-reverse;
}

.ai-assistant {
  align-self: flex-start;
}

.msg-avatar {
  width: 32px;
  height: 32px;
  margin-top: 2px;
  border-radius: 11px;
  background: #6a9bcc;
}

.ai-user .msg-avatar {
  background: #d97757;
}

.ai-msg-bubble {
  padding: 12px 14px;
  color: #302f2b;
  font-size: 14px;
  line-height: 1.7;
  word-break: break-word;
  white-space: pre-wrap;
  background: #fff;
  border: 1px solid #ebe7dc;
  border-radius: 16px;
  box-shadow: 0 10px 28px rgba(33, 32, 28, 0.06);
}

.ai-user .ai-msg-bubble {
  color: #fff;
  background: #788c5d;
  border-color: #788c5d;
}

.ai-input-area {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 44px;
  gap: 10px;
  padding: 16px 22px 20px;
  border-top: 1px solid #ebe7dc;
  background: rgba(250, 249, 245, 0.86);
}

.send-button {
  width: 44px;
  height: 44px;
  align-self: end;
  background: #d97757;
  border-color: #d97757;
}

.typing-dots {
  display: inline-flex;
  gap: 5px;
  min-width: 36px;
  vertical-align: middle;
}

.typing-dots .dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: #788c5d;
  animation: typing-bounce 1.2s infinite ease-in-out both;
}

.typing-dots .dot:nth-child(1) { animation-delay: -0.24s; }
.typing-dots .dot:nth-child(2) { animation-delay: -0.12s; }

@keyframes typing-bounce {
  0%, 80%, 100% { transform: scale(0.45); opacity: 0.45; }
  40% { transform: scale(1); opacity: 1; }
}

.tool-status-area {
  display: flex;
  flex-direction: column;
  gap: 6px;
  margin-bottom: 6px;
}

.tool-status {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  font-size: 12px;
  line-height: 1;
}

.tool-status.running {
  color: #788c5d;
}

.tool-status.done {
  color: #9b9488;
}

.tool-spinner {
  width: 12px;
  height: 12px;
  flex: 0 0 auto;
  border: 2px solid rgba(120, 140, 93, 0.28);
  border-top-color: #788c5d;
  border-radius: 50%;
  animation: tool-spin 0.8s linear infinite;
}

@keyframes tool-spin {
  to { transform: rotate(360deg); }
}

.chat-panel-enter-active,
.chat-panel-leave-active {
  transition: opacity 0.24s ease;
}

.chat-panel-enter-active .ai-chat-panel,
.chat-panel-leave-active .ai-chat-panel {
  transition: transform 0.24s cubic-bezier(0.16, 1, 0.3, 1);
}

.chat-panel-enter-from,
.chat-panel-leave-to {
  opacity: 0;
}

.chat-panel-enter-from .ai-chat-panel,
.chat-panel-leave-to .ai-chat-panel {
  transform: translateY(14px) scale(0.98);
}

@media (max-width: 760px) {
  .ai-chat-overlay {
    padding: 10px;
  }

  .ai-chat-panel {
    width: 100%;
    height: 92vh;
    grid-template-columns: 1fr;
    border-radius: 18px;
  }

  .ai-history {
    max-height: 180px;
    border-right: 0;
    border-bottom: 1px solid #e1ded2;
  }

  .history-list {
    flex-direction: row;
    overflow-x: auto;
    overflow-y: hidden;
  }

  .history-item {
    flex: 0 0 220px;
  }

  .ai-message {
    max-width: 94%;
  }
}
</style>
