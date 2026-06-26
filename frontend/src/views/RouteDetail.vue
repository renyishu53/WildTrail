<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { ChatDotRound } from '@element-plus/icons-vue'
import { getRouteDetail, likeRoute, commentRoute } from '../api/modules/routes'
import { getFavorites, addFavorite, removeFavorite } from '../api/modules/users'
import { useAuthStore } from '../stores/auth'
import { normalizeImages, getDifficultyLabel, getDifficultyType, getRouteCategoryLabel } from '../utils'

const route = useRoute()
const router = useRouter()
const authStore = useAuthStore()
const detail = ref<Record<string, any> | null>(null)
const loading = ref(true)
const comments = ref<Array<Record<string, any>>>([])
const commentText = ref('')
const isLiked = ref(false)
const isFavorited = ref(false)
const favoritedId = ref<number | null>(null)
const submittingComment = ref(false)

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
  ElMessage.warning('璇峰厛鐧诲綍')
  router.push({ path: '/login', query: { redirect: route.fullPath } })
  return false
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
    ElMessage.error(e.response?.data?.msg || e.message || '鍔犺浇璺嚎璇︽儏澶辫触')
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
    const likeData = (res.data?.data || {}) as Record<string, any>
    detail.value.likes = likeData.likes ?? detail.value.likes
    detail.value.likes_count = detail.value.likes
    isLiked.value = true
    ElMessage.success(res.data?.msg || '鐐硅禐鎴愬姛')
  } catch (e: any) {
    ElMessage.error(e.response?.data?.msg || e.message || '鐐硅禐澶辫触')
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
      ElMessage.success('宸插彇娑堟敹钘?')
      return
    }

    const res = await addFavorite('route', detail.value.id)
    const favoriteData = (res.data?.data || {}) as Record<string, any>
    favoritedId.value = Number(favoriteData.id || 0)
    isFavorited.value = true
    detail.value.favorites_count = Number(detail.value.favorites_count || 0) + 1
    ElMessage.success('宸叉敹钘?')
  } catch (e: any) {
    ElMessage.error(e.response?.data?.msg || e.message || '鏀惰棌澶辫触')
  }
}

function handleShare() {
  const url = window.location.href
  navigator.clipboard.writeText(url).then(() => {
    ElMessage.success('閾炬帴宸插鍒?')
  }).catch(() => {
    ElMessage.info(`鍒嗕韩閾炬帴锛?{url}`)
  })
}

async function handleComment() {
  if (!detail.value || !requireLogin()) return
  const text = commentText.value.trim()
  if (!text) {
    ElMessage.warning('璇疯緭鍏ヨ瘎璁哄唴瀹?')
    return
  }
  submittingComment.value = true
  try {
    await commentRoute(detail.value.id, text)
    ElMessage.success('璇勮鎴愬姛')
    commentText.value = ''
    const res = await getRouteDetail(routeId.value)
    comments.value = (res.data.data as Record<string, any>).comments || []
  } catch (e: any) {
    ElMessage.error(e.response?.data?.msg || e.message || '璇勮澶辫触')
  } finally {
    submittingComment.value = false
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
      <div class="cover-wrap">
        <el-carousel height="420px" indicator-position="outside" class="detail-carousel">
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
            <el-button :type="isLiked ? 'primary' : 'default'" @click="handleLike" round>
              馃憤 {{ detail.likes_count || detail.likes || 0 }}
            </el-button>
            <el-button :type="isFavorited ? 'warning' : 'default'" @click="handleFavorite" round>
              {{ isFavorited ? '宸叉敹钘? : '鏀惰棌' }} {{ detail.favorites_count || 0 }}
            </el-button>
            <el-button @click="handleShare" round>鍒嗕韩</el-button>
          </div>
        </div>

        <div class="tag-row">
          <el-tag v-if="detail.category" type="primary" effect="plain">{{ getRouteCategoryLabel(detail.category) }}</el-tag>
          <el-tag v-if="detail.difficulty" :type="getDifficultyType(detail.difficulty)" effect="plain">
            {{ getDifficultyLabel(detail.difficulty) }}
          </el-tag>
          <el-tag v-if="detail.region" type="info" effect="plain">{{ detail.region }}</el-tag>
        </div>

        <div class="info-row">
          <span v-if="detail.distance">璺濈锛歿{ detail.distance }} km</span>
          <span v-if="detail.elevation">鐖崌锛歿{ detail.elevation }} m</span>
          <span v-if="detail.season">鎺ㄨ崘瀛ｈ妭锛歿{ detail.season }}</span>
          <span>娴忚锛歿{ detail.views || 0 }}</span>
        </div>
      </div>

      <el-card class="section-card" shadow="never">
        <template #header><h3>璺嚎浠嬬粛</h3></template>
        <div class="rich-text" v-html="detail.description || '鏆傛棤浠嬬粛'"></div>
      </el-card>

      <el-card v-if="detail.supplies" class="section-card" shadow="never">
        <template #header><h3>瑁呭寤鸿</h3></template>
        <div class="rich-text" v-html="detail.supplies"></div>
      </el-card>

      <el-card v-if="detail.risk_tips" class="section-card risk-card" shadow="never">
        <template #header><h3>椋庨櫓鎻愮ず</h3></template>
        <div class="rich-text" v-html="detail.risk_tips"></div>
      </el-card>

      <el-card class="section-card" shadow="never">
        <template #header>
          <h3><el-icon><ChatDotRound /></el-icon> 璇勮 ({{ comments.length }})</h3>
        </template>

        <div class="comment-input">
          <el-input v-model="commentText" type="textarea" :rows="3" placeholder="鍐欎笅浣犵殑璇勮..." maxlength="500" show-word-limit />
          <el-button type="primary" :loading="submittingComment" class="comment-submit" @click="handleComment">鍙戣〃璇勮</el-button>
        </div>

        <div class="comment-list">
          <div v-for="c in comments" :key="c.id" class="comment-item">
            <div class="comment-user">
              <span class="comment-author">{{ c.username || c.user?.username || '鍖垮悕鐢ㄦ埛' }}</span>
              <span class="comment-time">{{ c.created_at || c.create_time }}</span>
            </div>
            <p class="comment-content">{{ c.content }}</p>
          </div>
          <el-empty v-if="comments.length === 0" description="鏆傛棤璇勮" />
        </div>
      </el-card>
    </template>

    <el-empty v-if="!loading && !detail" description="璺嚎涓嶅瓨鍦? />
  </div>
</template>

<style scoped>
.route-detail-page {
  padding-bottom: 40px;
}

.cover-wrap {
  border-radius: 12px;
  overflow: hidden;
  margin-bottom: 24px;
  background: #fff;
}

.detail-carousel {
  width: 100%;
}

.detail-image-frame {
  width: 100%;
  height: 420px;
  background: #f6f7fb;
  display: flex;
  align-items: center;
  justify-content: center;
}

.detail-cover {
  width: 100%;
  height: 100%;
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

.section-card {
  margin-bottom: 20px;
  border-radius: 8px;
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

.comment-user {
  display: flex;
  justify-content: space-between;
  margin-bottom: 6px;
  font-size: 13px;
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
</style>
