<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { Calendar, ChatDotRound, Collection, Star, UserFilled } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import { getBuddyDetail, applyBuddy, getApplicants, reviewApplicant, likeBuddy, commentBuddy } from '../api/modules/buddy'
import { addFavorite, removeFavorite, getFavorites } from '../api/modules/users'
import { useAuthStore } from '../stores/auth'
import { getFitnessLevelLabel, getBuddyStatusLabel } from '../utils'

type Dict = Record<string, any>

const route = useRoute()
const router = useRouter()
const authStore = useAuthStore()

const detail = ref<Dict | null>(null)
const loading = ref(true)
const applicants = ref<Dict[]>([])
const comments = ref<Dict[]>([])
const commentText = ref('')
const applyDialogVisible = ref(false)
const applyIntro = ref('')
const applying = ref(false)
const isLiked = ref(false)
const isFavorited = ref(false)
const favoritedId = ref<number | null>(null)

const isPublisher = computed(() => {
  if (!authStore.isLoggedIn || !detail.value) return false
  const currentUserId = authStore.user?.id
  return detail.value.publisher_id === currentUserId || detail.value.user_id === currentUserId
})

const canApply = computed(() => {
  const status = String(detail.value?.status || '')
  return !isPublisher.value && ['recruiting', 'active', '招募中'].includes(status)
})

function requireLogin(): boolean {
  if (authStore.isLoggedIn) return true
  ElMessage.warning('请先登录')
  router.push({ path: '/login', query: { redirect: route.fullPath } })
  return false
}

async function fetchDetail() {
  loading.value = true
  try {
    const res = await getBuddyDetail(route.params.id)
    detail.value = res.data.data || null
    comments.value = detail.value?.comments || []
    await checkFavorite()
    if (isPublisher.value) await fetchApplicants()
  } catch (e: any) {
    ElMessage.error(e.response?.data?.msg || e.message || '加载详情失败')
  } finally {
    loading.value = false
  }
}

async function fetchApplicants() {
  try {
    const res = await getApplicants(route.params.id)
    applicants.value = res.data?.data || []
  } catch {
    applicants.value = []
  }
}

async function checkFavorite() {
  if (!authStore.isLoggedIn || !detail.value?.id) return
  try {
    const res = await getFavorites()
    const found = (res.data?.data || []).find((item: Dict) => {
      return item.target_type === 'buddy' && Number(item.target_id) === Number(detail.value?.id)
    })
    isFavorited.value = !!found
    favoritedId.value = found ? Number(found.id) : null
  } catch {
    isFavorited.value = false
    favoritedId.value = null
  }
}

async function handleLike() {
  if (!detail.value || !requireLogin() || isLiked.value) return
  try {
    const res = await likeBuddy(detail.value.id)
    detail.value.likes_count = res.data?.data?.likes ?? ((detail.value.likes_count || 0) + 1)
    detail.value.likes = detail.value.likes_count
    isLiked.value = true
    ElMessage.success('已点赞')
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
      ElMessage.success('已取消收藏')
      return
    }

    const res = await addFavorite('buddy', detail.value.id)
    favoritedId.value = Number(res.data?.data?.id || 0)
    isFavorited.value = true
    ElMessage.success('已收藏')
  } catch (e: any) {
    ElMessage.error(e.response?.data?.msg || e.message || '收藏失败')
  }
}

async function handleComment() {
  const text = commentText.value.trim()
  if (!text) {
    ElMessage.warning('请输入评论内容')
    return
  }
  if (!detail.value || !requireLogin()) return

  try {
    await commentBuddy(detail.value.id, text)
    commentText.value = ''
    await fetchDetail()
    ElMessage.success('评论成功')
  } catch (e: any) {
    ElMessage.error(e.response?.data?.msg || e.message || '评论失败')
  }
}

function openApplyDialog() {
  if (!requireLogin()) return
  applyIntro.value = ''
  applyDialogVisible.value = true
}

async function handleApply() {
  const intro = applyIntro.value.trim()
  if (!intro) {
    ElMessage.warning('请填写自我介绍')
    return
  }
  if (!detail.value) return

  applying.value = true
  try {
    await applyBuddy(detail.value.id, intro)
    applyDialogVisible.value = false
    ElMessage.success('申请已提交')
  } catch (e: any) {
    ElMessage.error(e.response?.data?.msg || e.message || '申请失败')
  } finally {
    applying.value = false
  }
}

async function handleReview(row: Dict, action: 'approve' | 'reject') {
  if (!detail.value) return
  try {
    await reviewApplicant(detail.value.id, row.id || row.user_id, action)
    ElMessage.success(action === 'approve' ? '已通过申请' : '已拒绝申请')
    await fetchApplicants()
    await fetchDetail()
  } catch (e: any) {
    ElMessage.error(e.response?.data?.msg || e.message || '操作失败')
  }
}

onMounted(fetchDetail)
</script>

<template>
  <div class="buddy-detail-page" v-loading="loading">
    <template v-if="detail">
      <el-alert
        title="安全提示：户外结伴出行请确认对方身份、路线计划和应急方案，建议提前沟通装备与集合信息。"
        type="warning"
        :closable="false"
        show-icon
        class="safety-alert"
      />

      <el-card class="detail-card" shadow="never">
        <div class="detail-header">
          <div class="date-section">
            <el-icon :size="24" color="#1a7a44"><Calendar /></el-icon>
            <span class="departure-date">{{ detail.departure_date || detail.date || '待定' }}</span>
          </div>
          <el-tag :type="detail.status === 'recruiting' ? 'success' : 'info'" size="large" effect="plain">
            {{ getBuddyStatusLabel(detail.status) }}
          </el-tag>
        </div>

        <div class="info-section">
          <div class="info-item">
            <span class="info-label">路线</span>
            <span class="info-value">{{ detail.route_name || detail.custom_route || '自由路线' }}</span>
          </div>
          <div class="info-item">
            <span class="info-label">体能要求</span>
            <el-tag size="small" effect="plain">{{ getFitnessLevelLabel(detail.fitness_level) }}</el-tag>
          </div>
          <div class="info-item">
            <span class="info-label">剩余名额</span>
            <span class="info-value">{{ detail.recruit_count || detail.max_count || 0 }} 人</span>
          </div>
          <div class="info-item">
            <span class="info-label">发布者</span>
            <span class="info-value">{{ detail.username || detail.publisher_name || '用户 ' + detail.publisher_id }}</span>
          </div>
        </div>

        <div v-if="detail.description" class="desc-section">
          <h4>行程描述</h4>
          <p>{{ detail.description }}</p>
        </div>

        <div class="interaction-row">
          <el-button :type="isLiked ? 'primary' : ''" @click="handleLike">
            <el-icon><Star /></el-icon>
            {{ detail.likes_count || detail.likes || 0 }}
          </el-button>
          <el-button :type="isFavorited ? 'warning' : ''" @click="handleFavorite">
            <el-icon><Collection /></el-icon>
            {{ isFavorited ? '已收藏' : '收藏' }}
          </el-button>
        </div>

        <div v-if="canApply" class="apply-section">
          <el-button type="primary" size="large" @click="openApplyDialog">
            <el-icon><UserFilled /></el-icon>
            申请加入
          </el-button>
        </div>
      </el-card>

      <el-card class="section-card comment-card" shadow="never">
        <template #header>
          <h3><el-icon><ChatDotRound /></el-icon> 评论交流 ({{ comments.length }})</h3>
        </template>
        <div class="comment-input">
          <el-input
            v-model="commentText"
            type="textarea"
            :rows="3"
            placeholder="写下你的问题、装备情况或集合建议..."
            maxlength="300"
            show-word-limit
          />
          <el-button type="primary" @click="handleComment">发布评论</el-button>
        </div>
        <div v-if="comments.length" class="comment-list">
          <div v-for="c in comments" :key="c.id" class="comment-item">
            <div class="comment-meta">{{ c.username || '用户 ' + c.user_id }} · {{ c.created_at }}</div>
            <p>{{ c.content }}</p>
          </div>
        </div>
        <el-empty v-else description="暂无评论" />
      </el-card>

      <el-card v-if="isPublisher" class="section-card" shadow="never">
        <template #header>
          <h3>申请列表 ({{ applicants.length }})</h3>
        </template>
        <el-table v-if="applicants.length" :data="applicants" style="width: 100%">
          <el-table-column label="申请人" min-width="140">
            <template #default="{ row }">
              <div class="applicant-name">
                <span>{{ row.username || '用户 ' + row.user_id }}</span>
                <small>ID: {{ row.user_id || row.applicant_id }}</small>
              </div>
            </template>
          </el-table-column>
          <el-table-column label="自我介绍" prop="intro" min-width="220" />
          <el-table-column label="状态" width="110">
            <template #default="{ row }">
              <el-tag :type="row.status === 'approved' ? 'success' : row.status === 'rejected' ? 'danger' : 'warning'" size="small">
                {{ row.status === 'approved' ? '已通过' : row.status === 'rejected' ? '已拒绝' : '待审核' }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column v-if="detail.status === 'recruiting'" label="操作" width="170">
            <template #default="{ row }">
              <template v-if="row.status === 'pending'">
                <el-button size="small" type="success" @click="handleReview(row, 'approve')">通过</el-button>
                <el-button size="small" type="danger" @click="handleReview(row, 'reject')">拒绝</el-button>
              </template>
            </template>
          </el-table-column>
        </el-table>
        <el-empty v-else description="暂无申请" />
      </el-card>
    </template>

    <el-empty v-if="!loading && !detail" description="招募信息不存在" />

    <el-dialog v-model="applyDialogVisible" title="申请加入" width="440px">
      <el-form label-position="top">
        <el-form-item label="自我介绍">
          <el-input
            v-model="applyIntro"
            type="textarea"
            :rows="4"
            placeholder="介绍一下你的户外经验、装备情况和联系方式..."
            maxlength="300"
            show-word-limit
          />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="applyDialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="applying" @click="handleApply">提交申请</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<style scoped>
.buddy-detail-page {
  padding-bottom: 40px;
}

.safety-alert {
  margin-bottom: 24px;
}

.detail-card,
.section-card {
  border-radius: 8px;
  margin-bottom: 20px;
}

.detail-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 24px;
  flex-wrap: wrap;
  gap: 12px;
}

.date-section {
  display: flex;
  align-items: center;
  gap: 10px;
}

.departure-date {
  font-size: 24px;
  font-weight: 700;
  color: #333;
}

.info-section {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 16px;
  margin-bottom: 20px;
  padding-bottom: 20px;
  border-bottom: 1px solid #f0f0f0;
}

.info-item {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.info-label {
  font-size: 13px;
  color: #999;
}

.info-value {
  font-size: 15px;
  color: #333;
  font-weight: 500;
}

.desc-section h4,
.section-card h3 {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 16px;
  color: #333;
  margin: 0 0 8px;
}

.desc-section p {
  color: #666;
  line-height: 1.7;
  font-size: 14px;
  margin: 0;
}

.interaction-row {
  display: flex;
  gap: 10px;
  margin-top: 18px;
}

.apply-section {
  margin-top: 20px;
  text-align: center;
}

.comment-input {
  display: grid;
  gap: 10px;
  margin-bottom: 16px;
}

.comment-list {
  display: grid;
  gap: 12px;
}

.comment-item {
  padding: 12px;
  border: 1px solid #f0f0f0;
  border-radius: 8px;
}

.comment-meta {
  font-size: 12px;
  color: #999;
  margin-bottom: 6px;
}

.comment-item p {
  margin: 0;
  color: #444;
  line-height: 1.6;
}

.applicant-name {
  display: grid;
  gap: 2px;
}

.applicant-name small {
  color: #999;
}

@media (max-width: 640px) {
  .info-section {
    grid-template-columns: 1fr;
  }

  .departure-date {
    font-size: 20px;
  }
}
</style>
