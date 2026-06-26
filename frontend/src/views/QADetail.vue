<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ChatDotRound, Collection, User } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import { getQADetail, likeQA, replyQA } from '../api/modules/qa'
import { getFavorites, addFavorite, removeFavorite } from '../api/modules/users'
import { useAuthStore } from '../stores/auth'
import { getQACategoryLabel, getQATypeLabel } from '../utils'

type Dict = Record<string, any>

const route = useRoute()
const router = useRouter()
const authStore = useAuthStore()

const detail = ref<Dict | null>(null)
const loading = ref(true)
const replies = ref<Dict[]>([])
const replyText = ref('')
const replyTarget = ref<Dict | null>(null)
const submittingReply = ref(false)
const likedIds = ref<Set<number>>(new Set())
const favoriteIds = ref<Record<number, number>>({})

function idOf(item: Dict | null | undefined): number {
  return Number(item?.id || 0)
}

function likesOf(item: Dict | null | undefined): number {
  return Number(item?.likes_count ?? item?.likes ?? 0)
}

function displayName(item: Dict | null | undefined): string {
  return String(item?.username || item?.author_name || item?.user_name || item?.nickname || '')
}

function isLiked(item: Dict | null | undefined): boolean {
  return likedIds.value.has(idOf(item))
}

function isFavorited(item: Dict | null | undefined): boolean {
  return !!favoriteIds.value[idOf(item)]
}

async function fetchDetail() {
  loading.value = true
  try {
    const res = await getQADetail(route.params.id)
    detail.value = res.data.data
    replies.value = res.data.data.replies || []
    await fetchFavoriteStatus()
  } catch (e: any) {
    ElMessage.error(e.response?.data?.msg || e.message || '加载详情失败')
  } finally {
    loading.value = false
  }
}

async function fetchFavoriteStatus() {
  if (!authStore.isLoggedIn) return
  try {
    const res = await getFavorites()
    const map: Record<number, number> = {}
    for (const item of res.data?.data || []) {
      if (item.target_type === 'qa') map[Number(item.target_id)] = Number(item.id)
    }
    favoriteIds.value = map
  } catch {
    favoriteIds.value = {}
  }
}

function requireLogin(): boolean {
  if (authStore.isLoggedIn) return true
  ElMessage.warning('请先登录')
  router.push({ path: '/login', query: { redirect: route.fullPath } })
  return false
}

async function handleLike(item: Dict) {
  if (!requireLogin()) return
  const targetId = idOf(item)
  if (!targetId || likedIds.value.has(targetId)) return

  try {
    const res = await likeQA(targetId)
    likedIds.value = new Set([...likedIds.value, targetId])
    item.likes = res.data?.data?.likes ?? likesOf(item) + 1
    item.likes_count = item.likes
    ElMessage.success('点赞成功')
  } catch (e: any) {
    ElMessage.error(e.response?.data?.msg || e.message || '点赞失败')
  }
}

async function handleFavorite(item: Dict) {
  if (!requireLogin()) return
  const targetId = idOf(item)
  if (!targetId) return

  try {
    const favoriteId = favoriteIds.value[targetId]
    if (favoriteId) {
      await removeFavorite(favoriteId)
      const next = { ...favoriteIds.value }
      delete next[targetId]
      favoriteIds.value = next
      ElMessage.success('已取消收藏')
      return
    }

    const res = await addFavorite('qa', targetId)
    favoriteIds.value = { ...favoriteIds.value, [targetId]: Number(res.data?.data?.id || 0) }
    ElMessage.success('已收藏')
  } catch (e: any) {
    ElMessage.error(e.response?.data?.msg || e.message || '收藏失败')
  }
}

function startReply(item?: Dict) {
  if (!requireLogin()) return
  replyTarget.value = item || null
  replyText.value = item && displayName(item) ? `@${displayName(item)} ` : ''
}

async function handleReply() {
  if (!requireLogin()) return
  const text = replyText.value.trim()
  if (!text) {
    ElMessage.warning('请输入回复内容')
    return
  }

  submittingReply.value = true
  try {
    const targetId = replyTarget.value ? idOf(replyTarget.value) : idOf(detail.value)
    await replyQA(targetId, text)
    ElMessage.success('回复成功')
    replyText.value = ''
    replyTarget.value = null
    await fetchDetail()
  } catch (e: any) {
    ElMessage.error(e.response?.data?.msg || e.message || '回复失败')
  } finally {
    submittingReply.value = false
  }
}

onMounted(fetchDetail)
</script>

<template>
  <div class="qa-detail-page" v-loading="loading">
    <template v-if="detail">
      <el-card class="main-card" shadow="never">
        <div class="tag-row">
          <el-tag :type="detail.type === 'experience' ? 'success' : 'warning'" size="small" effect="plain">
            {{ detail.type_label || getQATypeLabel(detail.type) }}
          </el-tag>
          <el-tag v-if="detail.category" size="small" type="info" effect="plain">
            {{ detail.category_label || getQACategoryLabel(detail.category) }}
          </el-tag>
        </div>

        <h1 class="qa-title">{{ detail.title }}</h1>

        <div class="author-row">
          <el-avatar :size="44" :src="detail.avatar || ''">
            <el-icon><User /></el-icon>
          </el-avatar>
          <div>
            <div class="author-name">{{ displayName(detail) || '匿名用户' }}</div>
            <div class="author-time">{{ detail.created_at || '' }}</div>
          </div>
        </div>

        <div class="qa-content">{{ detail.content || '暂无内容' }}</div>

        <div class="action-row">
          <el-button :type="isLiked(detail) ? 'primary' : ''" @click="handleLike(detail)">
            👍 {{ likesOf(detail) }}
          </el-button>
          <el-button :type="isFavorited(detail) ? 'warning' : ''" @click="handleFavorite(detail)">
            <el-icon><Collection /></el-icon> {{ isFavorited(detail) ? '已收藏' : '收藏' }}
          </el-button>
          <el-button @click="startReply()">
            <el-icon><ChatDotRound /></el-icon> 回复
          </el-button>
        </div>
      </el-card>

      <el-card class="section-card" shadow="never">
        <template #header>
          <h3>评论与回复 ({{ replies.length }})</h3>
        </template>

        <div class="reply-input">
          <div v-if="replyTarget" class="reply-target">
            正在回复 {{ displayName(replyTarget) || '匿名用户' }}
            <el-button link type="primary" @click="replyTarget = null">改为回复主贴</el-button>
          </div>
          <el-input
            v-model="replyText"
            type="textarea"
            :rows="3"
            placeholder="写下你的评论或回复..."
            maxlength="800"
            show-word-limit
          />
          <el-button type="primary" :loading="submittingReply" @click="handleReply">发表回复</el-button>
        </div>

        <div class="replies-list">
          <div v-for="r in replies" :key="r.id" class="reply-item">
            <el-avatar :size="38" :src="r.avatar || ''">
              <el-icon><User /></el-icon>
            </el-avatar>
            <div class="reply-body">
              <div class="reply-meta">
                <strong>{{ displayName(r) || '匿名用户' }}</strong>
                <span>{{ r.created_at || '' }}</span>
              </div>
              <p class="reply-content">{{ r.content }}</p>
              <div class="reply-actions">
                <el-button link type="primary" @click="handleLike(r)">👍 {{ likesOf(r) }}</el-button>
                <el-button link type="primary" @click="handleFavorite(r)">
                  <el-icon><Collection /></el-icon> {{ isFavorited(r) ? '已收藏' : '收藏' }}
                </el-button>
                <el-button link type="primary" @click="startReply(r)">
                  <el-icon><ChatDotRound /></el-icon> 回复
                </el-button>
              </div>
            </div>
          </div>
          <el-empty v-if="replies.length === 0" description="暂无回复" />
        </div>
      </el-card>
    </template>

    <el-empty v-if="!loading && !detail" description="内容不存在" />
  </div>
</template>

<style scoped>
.qa-detail-page {
  padding-bottom: 40px;
}

.main-card,
.section-card {
  border-radius: 8px;
  margin-bottom: 20px;
}

.tag-row {
  display: flex;
  gap: 8px;
  margin-bottom: 14px;
}

.qa-title {
  font-size: 26px;
  margin: 0 0 16px;
  color: #222;
}

.author-row {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-bottom: 20px;
}

.author-name {
  font-weight: 600;
  color: #333;
}

.author-time {
  font-size: 12px;
  color: #999;
}

.qa-content {
  line-height: 1.8;
  color: #444;
  white-space: pre-wrap;
  padding-bottom: 20px;
  border-bottom: 1px solid #eee;
}

.action-row {
  display: flex;
  gap: 10px;
  margin-top: 16px;
}

.section-card h3 {
  margin: 0;
  color: #222;
  font-size: 16px;
}

.reply-input {
  display: grid;
  gap: 10px;
  margin-bottom: 20px;
}

.reply-target {
  font-size: 13px;
  color: #666;
}

.replies-list {
  display: grid;
  gap: 14px;
}

.reply-item {
  display: flex;
  gap: 12px;
  padding: 14px 0;
  border-bottom: 1px dashed #eee;
}

.reply-body {
  flex: 1;
  min-width: 0;
}

.reply-meta {
  display: flex;
  justify-content: space-between;
  gap: 12px;
  color: #999;
  font-size: 13px;
  margin-bottom: 6px;
}

.reply-content {
  margin: 0 0 8px;
  color: #444;
  line-height: 1.7;
  white-space: pre-wrap;
}

.reply-actions {
  display: flex;
  gap: 12px;
  flex-wrap: wrap;
}
</style>
