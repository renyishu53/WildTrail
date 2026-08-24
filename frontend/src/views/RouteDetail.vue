<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { ArrowLeft, ChatDotRound, Clock, Refresh, View, UserFilled } from '@element-plus/icons-vue'
import FavoriteIcon from '../components/FavoriteIcon.vue'
import LikeIcon from '../components/LikeIcon.vue'
import PrivateMessageDialog from '../components/PrivateMessageDialog.vue'
import DestinationEnvCard from '../components/DestinationEnvCard.vue'
import { commentRoute, getRouteDetail, likeRoute, likeRouteComment, replyRouteComment } from '../api/modules/routes'
import { addFavorite, getFavorites, removeFavorite } from '../api/modules/users'
import { useAuthStore } from '../stores/auth'
import { getDifficultyLabel, getDifficultyType, getRouteCategoryLabel, normalizeImages } from '../utils'

const route = useRoute()
const router = useRouter()
const authStore = useAuthStore()
const detail = ref<Record<string, any> | null>(null)
const loading = ref(true)
const comments = ref<Array<Record<string, any>>>([])
const commentText = ref('')
const replyText = ref<Record<number, string>>({})
const replyingTo = ref<number | null>(null)
const isLiked = ref(false)
const isFavorited = ref(false)
const favoritedId = ref<number | null>(null)
const submittingComment = ref(false)
const messageDialogVisible = ref(false)
const messageTarget = ref<Record<string, any> | null>(null)

const routeId = computed(() => {
  const id = route.params.id
  return Array.isArray(id) ? id[0] : id
})

const detailImages = computed(() => {
  if (!detail.value) return normalizeImages(null)
  return normalizeImages(detail.value.images || detail.value.cover_image || detail.value.cover).slice(0, 3)
})

function requireLogin(): boolean {
  if (authStore.isLoggedIn) return true
  ElMessage.warning('请先登录')
  router.push({ path: '/login', query: { redirect: route.fullPath } })
  return false
}

function openPrivateMessage(user: Record<string, any>) {
  if (!requireLogin()) return
  const userId = Number(user.user_id || user.author_id || user.publisher_id || 0)
  if (!userId || userId === authStore.user?.id) return
  messageTarget.value = {
    user_id: userId,
    username: user.username || user.author_name || user.publisher_name,
    avatar: user.avatar,
  }
  messageDialogVisible.value = true
}

async function fetchDetail() {
  loading.value = true
  try {
    const res = await getRouteDetail(routeId.value)
    const data = res.data.data as Record<string, any>
    detail.value = data
    comments.value = data.comments || []
    isLiked.value = !!data.is_liked
    isFavorited.value = !!data.is_favorited
  } catch (e: any) {
    ElMessage.error(e.response?.data?.msg || e.message || '加载路线详情失败')
  } finally {
    loading.value = false
  }
}

async function fetchFavoriteStatus() {
  if (!authStore.isLoggedIn || !detail.value?.id) return
  try {
    const res = await getFavorites()
    const found = (res.data?.data || []).find((f: Record<string, any>) => {
      return f.target_type === 'route' && Number(f.target_id) === Number(detail.value?.id)
    })
    isFavorited.value = !!found
    favoritedId.value = found ? Number(found.id) : null
  } catch {
    // ignore
  }
}

async function handleLike() {
  if (!detail.value || !requireLogin()) return
  try {
    const res = await likeRoute(detail.value.id)
    const likeData = res.data?.data
    detail.value.likes = likeData?.likes ?? detail.value.likes
    detail.value.likes_count = detail.value.likes
    isLiked.value = !!likeData?.is_liked
    ElMessage.success(res.data?.msg || '点赞成功')
  } catch (e: any) {
    ElMessage.error(e.response?.data?.msg || e.message || '点赞失败')
  }
}

async function handleFavorite() {
  if (!detail.value || !requireLogin()) return
  try {
    if (isFavorited.value && favoritedId.value) {
      await removeFavorite(favoritedId.value)
      isFavorited.value = false
      favoritedId.value = null
      detail.value.favorites_count = Math.max(0, Number(detail.value.favorites_count || 0) - 1)
      ElMessage.success('已取消收藏')
      return
    }

    const res = await addFavorite('route', detail.value.id)
    favoritedId.value = Number((res.data?.data as Record<string, any> | null)?.id || 0)
    isFavorited.value = true
    detail.value.favorites_count = Number(detail.value.favorites_count || 0) + 1
    ElMessage.success('已收藏')
  } catch (e: any) {
    ElMessage.error(e.response?.data?.msg || e.message || '收藏失败')
  }
}

async function handleComment() {
  if (!detail.value || !requireLogin()) return
  const text = commentText.value.trim()
  if (!text) {
    ElMessage.warning('请输入评论内容')
    return
  }
  submittingComment.value = true
  try {
    await commentRoute(detail.value.id, text)
    ElMessage.success('评论成功')
    commentText.value = ''
    await refreshComments()
  } catch (e: any) {
    ElMessage.error(e.response?.data?.msg || e.message || '评论失败')
  } finally {
    submittingComment.value = false
  }
}

async function refreshComments() {
  const res = await getRouteDetail(routeId.value)
  comments.value = (res.data.data as Record<string, any>).comments || []
}

function toggleReply(commentId: number) {
  if (!requireLogin()) return
  replyingTo.value = replyingTo.value === commentId ? null : commentId
  if (!replyText.value[commentId]) replyText.value[commentId] = ''
}

async function handleReply(commentId: number) {
  if (!detail.value || !requireLogin()) return
  const text = (replyText.value[commentId] || '').trim()
  if (!text) {
    ElMessage.warning('请输入回复内容')
    return
  }
  try {
    await replyRouteComment(detail.value.id, commentId, text)
    replyText.value[commentId] = ''
    replyingTo.value = null
    await refreshComments()
    ElMessage.success('回复成功')
  } catch (e: any) {
    ElMessage.error(e.response?.data?.msg || e.message || '回复失败')
  }
}

async function handleCommentLike(item: Record<string, any>) {
  if (!requireLogin()) return
  try {
    const res = await likeRouteComment(item.id)
    const likeData = res.data?.data
    item.likes = likeData?.likes ?? item.likes
    item.likes_count = item.likes
    item.is_liked = !!likeData?.is_liked
    ElMessage.success(res.data?.msg || (item.is_liked ? '点赞成功' : '已取消点赞'))
  } catch (e: any) {
    ElMessage.error(e.response?.data?.msg || e.message || '点赞失败')
  }
}

onMounted(async () => {
  await fetchDetail()
  await fetchFavoriteStatus()
})
</script>

<template>
  <div class="route-detail-page" v-loading="loading">
    <template v-if="detail">
      <div class="detail-toolbar">
        <el-button plain @click="router.push('/routes')">
          <el-icon><ArrowLeft /></el-icon>
          返回路线列表
        </el-button>
      </div>

      <div class="cover-wrap">
        <el-carousel height="460px" indicator-position="outside" class="detail-carousel">
          <el-carousel-item v-for="img in detailImages" :key="img">
            <div class="detail-image-frame">
              <el-image :src="img" fit="contain" :preview-src-list="detailImages" class="detail-cover" />
            </div>
          </el-carousel-item>
        </el-carousel>
      </div>

      <div class="detail-header">
        <div class="title-row">
          <h1>{{ detail.title || detail.name }}</h1>
          <div class="action-buttons">
            <el-button :class="{ active: isLiked }" class="reaction-button like-button" round @click="handleLike">
              <LikeIcon />
              {{ detail.likes_count || detail.likes || 0 }}
            </el-button>
            <el-button :class="{ active: isFavorited }" class="reaction-button favorite-button" round @click="handleFavorite">
              <FavoriteIcon />
              {{ isFavorited ? '已收藏' : '收藏' }} {{ detail.favorites_count || 0 }}
            </el-button>
          </div>
        </div>

        <div class="tag-row">
          <el-tag v-if="detail.category" type="primary" effect="plain">{{ getRouteCategoryLabel(detail.category) }}</el-tag>
          <el-tag v-if="detail.difficulty" :type="getDifficultyType(detail.difficulty)" effect="plain">
            {{ getDifficultyLabel(detail.difficulty) }}
          </el-tag>
          <el-tag v-if="detail.region" type="info" effect="plain">{{ detail.region }}</el-tag>
          <el-tag v-if="detail.season" type="success" effect="plain">{{ detail.season }}</el-tag>
        </div>

        <div class="info-row">
          <span v-if="detail.distance">距离：{{ detail.distance }} km</span>
          <span v-if="detail.elevation">爬升：{{ detail.elevation }} m</span>
          <span class="info-metric like-metric"><LikeIcon />{{ detail.likes_count || detail.likes || 0 }}</span>
          <span class="info-metric favorite-metric"><FavoriteIcon />{{ detail.favorites_count || 0 }}</span>
          <span class="info-metric"><el-icon><View /></el-icon>{{ detail.views || 0 }}</span>
        </div>

        <div v-if="detail.publisher_name" class="publisher-row">
          <el-avatar
            class="clickable-avatar"
            :size="36"
            :src="detail.publisher_avatar || ''"
            @click.stop="openPrivateMessage({ user_id: detail.publisher_id, username: detail.publisher_name, avatar: detail.publisher_avatar })"
          >
            <el-icon><UserFilled /></el-icon>
          </el-avatar>
          <span class="publisher-label">发布者</span>
          <span class="publisher-name">{{ detail.publisher_name }}</span>
        </div>
      </div>

      <!-- 目的地环境卡：天气查询地点为路线目的地，而非用户当前位置 -->
      <DestinationEnvCard v-if="detail?.region" :region="detail.region" :scenic="detail.region" class="section-card-wrap" />

      <el-card class="section-card route-plan-card" shadow="never">
        <template #header><h3>行程参数</h3></template>
        <div class="plan-grid">
          <div class="plan-item"><span>预计耗时</span><strong>{{ detail.estimated_duration_hours ? `${detail.estimated_duration_hours} 小时` : '待补充' }}</strong></div>
          <div class="plan-item"><span>信息完整度</span><strong>{{ detail.completeness_score ?? 0 }}%</strong></div>
          <div class="plan-item"><span>最近更新</span><strong>{{ detail.updated_at?.slice(0, 10) || detail.created_at?.slice(0, 10) || '暂无' }}</strong></div>
          <div class="plan-item"><span>数据状态</span><strong :class="{ 'fresh-value': (detail.freshness_days ?? 999) <= 30 }"><el-icon><Refresh /></el-icon>{{ (detail.freshness_days ?? 999) <= 30 ? '近 30 天更新' : '建议出发前复核' }}</strong></div>
        </div>
        <p class="plan-note"><el-icon><Clock /></el-icon>耗时为基于距离和爬升的行进时间估算，实际以天气、路况和个人节奏为准。</p>
      </el-card>

      <el-card v-if="detail.waypoints?.length" class="section-card" shadow="never">
        <template #header><h3>关键节点</h3></template>
        <div class="waypoint-list">
          <div v-for="point in detail.waypoints" :key="point.id" class="waypoint-item">
            <span class="waypoint-index">{{ point.sequence }}</span>
            <div class="waypoint-main">
              <strong>{{ point.name }}</strong>
              <span>{{ point.distance_from_start ? `${point.distance_from_start} km` : '距离待补充' }}<template v-if="point.elevation"> · 海拔 {{ point.elevation }} m</template></span>
              <small v-if="point.note">{{ point.note }}</small>
            </div>
          </div>
        </div>
      </el-card>

      <el-card class="section-card" shadow="never">
        <template #header><h3>路线介绍</h3></template>
        <div class="rich-text" v-html="detail.description || '暂无介绍'"></div>
      </el-card>

      <el-card v-if="detail.supplies" class="section-card" shadow="never">
        <template #header><h3>装备建议</h3></template>
        <div class="rich-text" v-html="detail.supplies"></div>
      </el-card>

      <el-card v-if="detail.risk_tips" class="section-card risk-card" shadow="never">
        <template #header><h3>风险提示</h3></template>
        <div class="rich-text" v-html="detail.risk_tips"></div>
      </el-card>

      <el-card class="section-card" shadow="never">
        <template #header>
          <h3><el-icon><ChatDotRound /></el-icon> 评论 ({{ comments.length }})</h3>
        </template>

        <div class="comment-input">
          <el-input v-model="commentText" type="textarea" :rows="3" placeholder="写下你的评论..." maxlength="500" show-word-limit />
          <el-button type="primary" :loading="submittingComment" class="comment-submit" @click="handleComment">发表评论</el-button>
        </div>

        <div class="comment-list">
          <div v-for="c in comments" :key="c.id" class="comment-item">
            <div class="comment-head">
              <el-avatar class="clickable-avatar" :size="38" :src="c.avatar || ''" @click.stop="openPrivateMessage(c)">
                {{ (c.username || '用').slice(0, 1) }}
              </el-avatar>
              <div class="comment-user">
                <span class="comment-author">{{ c.username || c.user?.username || '匿名用户' }}</span>
                <span class="comment-time">{{ c.created_at || c.create_time }}</span>
              </div>
            </div>
            <p class="comment-content">{{ c.content }}</p>
            <div class="comment-actions">
              <el-button link :class="{ active: c.is_liked }" class="comment-reaction like-button" @click="handleCommentLike(c)">
                <LikeIcon />
                {{ c.likes_count || c.likes || 0 }}
              </el-button>
              <el-button link type="primary" @click="toggleReply(c.id)">回复</el-button>
            </div>
            <div v-if="c.replies?.length" class="reply-list">
              <div v-for="r in c.replies" :key="r.id" class="reply-item">
                <div class="reply-head">
                  <el-avatar class="clickable-avatar" :size="30" :src="r.avatar || ''" @click.stop="openPrivateMessage(r)">
                    {{ (r.username || '用').slice(0, 1) }}
                  </el-avatar>
                  <div class="reply-meta">
                    <span class="comment-author">{{ r.username || '匿名用户' }}</span>
                    <span class="comment-time">{{ r.created_at }}</span>
                  </div>
                </div>
                <p class="comment-content">{{ r.content }}</p>
                <el-button link :class="{ active: r.is_liked }" class="comment-reaction like-button" @click="handleCommentLike(r)">
                  <LikeIcon />
                  {{ r.likes_count || r.likes || 0 }}
                </el-button>
              </div>
            </div>
            <div v-if="replyingTo === c.id" class="reply-input">
              <el-input v-model="replyText[c.id]" type="textarea" :rows="2" placeholder="写下你的回复..." maxlength="300" show-word-limit />
              <div class="reply-input-actions">
                <el-button size="small" @click="replyingTo = null">取消</el-button>
                <el-button size="small" type="primary" @click="handleReply(c.id)">回复</el-button>
              </div>
            </div>
          </div>
          <el-empty v-if="comments.length === 0" description="暂无评论" />
        </div>
      </el-card>
    </template>

    <el-empty v-if="!loading && !detail" description="路线不存在" />
    <PrivateMessageDialog v-model="messageDialogVisible" :target-user="messageTarget" />
  </div>
</template>

<style scoped>
.route-detail-page {
  padding-bottom: 40px;
}

.detail-toolbar {
  margin-bottom: 16px;
}

.cover-wrap {
  border-radius: 12px;
  overflow: hidden;
  margin-bottom: 24px;
  background: #f6f7fb;
}

.detail-carousel {
  width: 100%;
}

.detail-image-frame {
  width: 100%;
  height: 460px;
  background: #f6f7fb;
  display: flex;
  align-items: center;
  justify-content: center;
}

.detail-cover {
  width: 100%;
  height: 100%;
}

.detail-cover :deep(img) {
  object-fit: contain;
}

.detail-header {
  margin-bottom: 24px;
}

.title-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 12px;
  margin-bottom: 12px;
}

.title-row h1 {
  font-size: 30px;
  font-weight: 800;
  margin: 0;
  color: #1a1a1a;
}

.action-buttons,
.tag-row,
.info-row {
  display: flex;
  gap: 10px;
  flex-wrap: wrap;
}

.tag-row {
  margin-bottom: 14px;
}

.info-row {
  color: #666;
  font-size: 14px;
}

.info-metric {
  display: inline-flex;
  align-items: center;
  gap: 4px;
}

.info-metric .el-icon {
  color: #1a7a44;
}

.publisher-row {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-top: 14px;
  padding-top: 14px;
  border-top: 1px solid #f0f0f0;
}

.publisher-label {
  font-size: 13px;
  color: #999;
}

.publisher-name {
  font-size: 14px;
  color: #333;
  font-weight: 500;
}

.clickable-avatar {
  cursor: pointer;
  flex-shrink: 0;
  transition: transform 0.2s ease, box-shadow 0.2s ease;
}

.clickable-avatar:hover {
  transform: translateY(-1px);
  box-shadow: 0 4px 12px rgba(64, 158, 255, 0.22);
}

.reaction-button {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  color: #777;
  border-color: #dcdfe6;
  background: #fff;
}

.reaction-button :deep(span) {
  display: inline-flex;
  align-items: center;
  gap: 5px;
}

.reaction-button:hover,
.reaction-button:focus {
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

.like-metric,
.favorite-metric {
  color: #777;
}

.section-card {
  margin-bottom: 20px;
  border-radius: 8px;
}

.section-card-wrap {
  display: block;
  margin-bottom: 20px;
}

.route-plan-card {
  border-top: 3px solid #3a8f6b;
}

.plan-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 14px;
}

.plan-item {
  display: flex;
  flex-direction: column;
  gap: 6px;
  padding: 12px;
  background: #f7faf8;
  border-radius: 6px;
}

.plan-item span {
  color: #8b949e;
  font-size: 12px;
}

.plan-item strong {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  color: #26352d;
  font-size: 15px;
}

.fresh-value {
  color: #2f8f62 !important;
}

.plan-note {
  display: flex;
  align-items: center;
  gap: 5px;
  margin: 14px 0 0;
  color: #89918b;
  font-size: 12px;
}

.waypoint-list {
  display: grid;
  gap: 12px;
}

.waypoint-item {
  display: flex;
  gap: 12px;
  align-items: flex-start;
}

.waypoint-index {
  display: inline-grid;
  place-items: center;
  width: 26px;
  height: 26px;
  flex: 0 0 26px;
  border-radius: 50%;
  color: #fff;
  background: #3a8f6b;
  font-size: 12px;
  font-weight: 700;
}

.waypoint-main {
  display: grid;
  gap: 3px;
}

.waypoint-main strong {
  color: #2b332e;
}

.waypoint-main span,
.waypoint-main small {
  color: #8b949e;
  font-size: 12px;
}

.section-card h3 {
  display: flex;
  align-items: center;
  gap: 6px;
  margin: 0;
  font-size: 16px;
  color: #333;
}

.rich-text {
  line-height: 1.8;
  color: #555;
  font-size: 14px;
}

.risk-card {
  border-left: 4px solid #e6a23c;
}

.comment-input {
  margin-bottom: 20px;
}

.comment-submit {
  margin-top: 10px;
}

.comment-list {
  border-top: 1px solid #eee;
  padding-top: 16px;
}

.comment-item {
  padding: 14px 0;
  border-bottom: 1px dashed #f0f0f0;
}

.comment-head,
.reply-head {
  display: flex;
  align-items: flex-start;
  gap: 10px;
  margin-bottom: 6px;
}

.comment-user {
  display: flex;
  flex: 1;
  justify-content: space-between;
  font-size: 13px;
}

.clickable-avatar {
  cursor: pointer;
  flex: 0 0 auto;
}

.comment-author {
  font-weight: 600;
  color: #333;
}

.comment-time {
  color: #aaa;
}

.comment-content {
  margin: 0;
  color: #555;
  line-height: 1.6;
}

.comment-actions {
  display: flex;
  gap: 10px;
  margin-top: 8px;
}

.comment-reaction {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  color: #777;
}

.comment-reaction :deep(span) {
  display: inline-flex;
  align-items: center;
  gap: 4px;
}

.comment-reaction.active {
  color: #409eff;
}

.reply-list {
  margin-top: 10px;
  padding-left: 14px;
  border-left: 2px solid #e8e8e8;
}

.reply-item {
  padding: 8px 0;
}

.reply-meta {
  display: flex;
  flex: 1;
  justify-content: space-between;
  margin-bottom: 4px;
  font-size: 13px;
}

.reply-input {
  margin-top: 10px;
}

.reply-input-actions {
  display: flex;
  justify-content: flex-end;
  gap: 8px;
  margin-top: 8px;
}

@media (max-width: 768px) {
  .detail-image-frame {
    height: 320px;
  }

  .plan-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}
</style>
