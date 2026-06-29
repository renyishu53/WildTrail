<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ArrowLeft, ChatDotRound, User } from '@element-plus/icons-vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import FavoriteIcon from '../components/FavoriteIcon.vue'
import LikeIcon from '../components/LikeIcon.vue'
import PrivateMessageDialog from '../components/PrivateMessageDialog.vue'
import { deleteQA, getQADetail, likeQA, replyQA } from '../api/modules/qa'
import { addFavorite, getFavorites, removeFavorite } from '../api/modules/users'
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
const messageDialogVisible = ref(false)
const messageTarget = ref<Dict | null>(null)

const routeId = computed(() => {
  const id = route.params.id
  return Array.isArray(id) ? id[0] : id
})

const isOwner = computed(() => !!detail.value && detail.value.author_id === authStore.user?.id)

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

function requireLogin(): boolean {
  if (authStore.isLoggedIn) return true
  ElMessage.warning('请先登录')
  router.push({ path: '/login', query: { redirect: route.fullPath } })
  return false
}

function openPrivateMessage(user: Dict | null | undefined) {
  if (!user || !requireLogin()) return
  const userId = Number(user.user_id || user.author_id || 0)
  if (!userId || userId === authStore.user?.id) return
  messageTarget.value = {
    user_id: userId,
    username: displayName(user),
    avatar: user.avatar,
  }
  messageDialogVisible.value = true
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

async function fetchDetail() {
  loading.value = true
  try {
    const res = await getQADetail(routeId.value)
    const data = res.data.data
    detail.value = data
    replies.value = data?.replies || []
    const nextLikedIds = new Set<number>()
    if (data?.is_liked) nextLikedIds.add(Number(data.id))
    for (const reply of replies.value) {
      if (reply.is_liked) nextLikedIds.add(Number(reply.id))
    }
    likedIds.value = nextLikedIds
    await fetchFavoriteStatus()
  } catch (e: any) {
    if (e.response?.status === 404) {
      router.replace('/qa')
    } else {
      ElMessage.error(e.response?.data?.msg || e.message || '加载详情失败')
    }
  } finally {
    loading.value = false
  }
}

async function handleLike(item: Dict) {
  if (!requireLogin()) return
  const targetId = idOf(item)
  if (!targetId) return

  try {
    const res = await likeQA(targetId)
    const likeData = res.data?.data
    const next = new Set(likedIds.value)
    if (likeData?.is_liked) {
      next.add(targetId)
    } else {
      next.delete(targetId)
    }
    likedIds.value = next
    item.likes = likeData?.likes ?? Math.max(0, likesOf(item) + (likeData?.is_liked ? 1 : -1))
    item.likes_count = item.likes
    ElMessage.success(likeData?.is_liked ? '点赞成功' : '已取消点赞')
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
    favoriteIds.value = { ...favoriteIds.value, [targetId]: Number((res.data?.data as Record<string, any> | null)?.id || 0) }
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

function handleEdit() {
  if (!detail.value?.id) return
  router.push(`/qa/${detail.value.id}/edit`)
}

async function handleDelete() {
  if (!detail.value?.id) return
  try {
    await ElMessageBox.confirm('删除后将无法恢复，确认删除这条内容吗？', '删除内容', {
      confirmButtonText: '确认删除',
      cancelButtonText: '取消',
      type: 'warning',
    })
    await deleteQA(detail.value.id)
    ElMessage.success('内容已删除')
    router.replace('/qa')
  } catch (e: any) {
    if (e !== 'cancel') ElMessage.error(e.response?.data?.msg || e.message || '删除失败')
  }
}

onMounted(fetchDetail)
</script>

<template>
  <div class="qa-detail-page" v-loading="loading">
    <template v-if="detail">
      <div class="detail-toolbar">
        <el-button plain @click="router.push('/qa')">
          <el-icon><ArrowLeft /></el-icon>
          返回问答页面
        </el-button>
      </div>

      <el-card class="main-card" shadow="never">
        <div class="tag-row">
          <el-tag :type="detail.type === 'experience' ? 'success' : 'warning'" size="small" effect="plain">
            {{ detail.type_label || getQATypeLabel(detail.type) }}
          </el-tag>
          <el-tag v-if="detail.category" size="small" type="info" effect="plain">
            {{ detail.category_label || getQACategoryLabel(detail.category) }}
          </el-tag>
          <el-tag v-if="detail.status === 'pending'" size="small" type="warning" effect="dark">待审核</el-tag>
          <el-tag v-if="detail.status === 'rejected'" size="small" type="danger" effect="dark">已驳回</el-tag>
        </div>

        <h1 class="qa-title">{{ detail.title }}</h1>

        <div class="author-row">
          <el-avatar class="clickable-avatar" :size="44" :src="detail.avatar || ''" @click.stop="openPrivateMessage(detail)">
            <el-icon><User /></el-icon>
          </el-avatar>
          <div>
            <div class="author-name">{{ displayName(detail) || '匿名用户' }}</div>
            <div class="author-time">{{ detail.created_at || '' }}</div>
          </div>
          <div v-if="isOwner" class="owner-actions">
            <el-button size="small" @click="handleEdit">编辑</el-button>
            <el-button size="small" type="danger" plain @click="handleDelete">删除</el-button>
          </div>
        </div>

        <div class="qa-content">{{ detail.content || '暂无内容' }}</div>

        <div class="action-row">
          <el-button :class="{ active: isLiked(detail) }" class="reaction-button like-button" @click="handleLike(detail)">
            <LikeIcon />
            {{ likesOf(detail) }}
          </el-button>
          <el-button :class="{ active: isFavorited(detail) }" class="reaction-button favorite-button" @click="handleFavorite(detail)">
            <FavoriteIcon />
            {{ isFavorited(detail) ? '已收藏' : '收藏' }}
          </el-button>
          <el-button @click="startReply()">
            <el-icon><ChatDotRound /></el-icon>
            回复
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
            <el-button link type="primary" @click="replyTarget = null">改为回复主帖</el-button>
          </div>
          <el-input v-model="replyText" type="textarea" :rows="3" placeholder="写下你的评论或回复..." maxlength="800" show-word-limit />
          <el-button type="primary" :loading="submittingReply" @click="handleReply">发表回复</el-button>
        </div>

        <div class="replies-list">
          <div v-for="r in replies" :key="r.id" class="reply-item">
            <el-avatar class="clickable-avatar" :size="38" :src="r.avatar || ''" @click.stop="openPrivateMessage(r)">
              <el-icon><User /></el-icon>
            </el-avatar>
            <div class="reply-body">
              <div class="reply-meta">
                <strong>{{ displayName(r) || '匿名用户' }}</strong>
                <span>{{ r.created_at || '' }}</span>
              </div>
              <p class="reply-content">{{ r.content }}</p>
              <div class="reply-actions">
                <el-button link :class="{ active: isLiked(r) }" class="reply-reaction like-button" @click="handleLike(r)">
                  <LikeIcon />
                  {{ likesOf(r) }}
                </el-button>
                <el-button link :class="{ active: isFavorited(r) }" class="reply-reaction favorite-button" @click="handleFavorite(r)">
                  <FavoriteIcon />
                  {{ isFavorited(r) ? '已收藏' : '收藏' }}
                </el-button>
                <el-button link type="primary" @click="startReply(r)">
                  <el-icon><ChatDotRound /></el-icon>
                  回复
                </el-button>
              </div>
            </div>
          </div>
          <el-empty v-if="replies.length === 0" description="暂无回复" />
        </div>
      </el-card>
    </template>

    <el-empty v-if="!loading && !detail" description="内容不存在" />
    <PrivateMessageDialog v-model="messageDialogVisible" :target-user="messageTarget" />
  </div>
</template>

<style scoped>
.qa-detail-page {
  padding-bottom: 40px;
}

.detail-toolbar {
  margin-bottom: 16px;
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

.owner-actions {
  margin-left: auto;
  display: inline-flex;
  gap: 8px;
}

.author-name {
  font-weight: 600;
  color: #333;
}

.author-time {
  font-size: 12px;
  color: #999;
}

.clickable-avatar {
  cursor: pointer;
  transition: transform 0.2s ease, box-shadow 0.2s ease;
}

.clickable-avatar:hover {
  transform: translateY(-1px);
  box-shadow: 0 4px 12px rgba(64, 158, 255, 0.22);
}

.qa-content {
  line-height: 1.8;
  color: #444;
  white-space: pre-wrap;
  padding-bottom: 20px;
  border-bottom: 1px solid #eee;
}

.action-row,
.reply-actions {
  display: flex;
  gap: 10px;
  flex-wrap: wrap;
}

.action-row {
  margin-top: 16px;
}

.reaction-button,
.reply-reaction {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  color: #777;
  border-color: #dcdfe6;
  background: #fff;
}

.reaction-button :deep(span),
.reply-reaction :deep(span) {
  display: inline-flex;
  align-items: center;
  gap: 5px;
}

.reaction-button:hover,
.reaction-button:focus,
.reply-reaction:hover,
.reply-reaction:focus {
  color: #777;
  border-color: #c8cdd4;
  background: #fff;
}

.like-button.active {
  color: #409eff;
  border-color: #409eff;
  background: #ecf5ff;
}

.favorite-button.active {
  color: #f5a623;
  border-color: #f5a623;
  background: #fff8e8;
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
</style>
