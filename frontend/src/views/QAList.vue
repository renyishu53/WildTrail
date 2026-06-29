<script setup lang="ts">
import { reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { ChatDotRound, Plus, Search, User, View } from '@element-plus/icons-vue'
import { getQAList } from '../api/modules/qa'
import { getQACategoryLabel, getQATypeLabel } from '../utils'
import AppPagination from '../components/AppPagination.vue'
import LikeIcon from '../components/LikeIcon.vue'
import PrivateMessageDialog from '../components/PrivateMessageDialog.vue'
import { useAuthStore } from '../stores/auth'

const router = useRouter()
const route = useRoute()
const authStore = useAuthStore()
const loading = ref(false)
const list = ref<Array<Record<string, any>>>([])
const total = ref(0)
const messageDialogVisible = ref(false)
const messageTarget = ref<Record<string, any> | null>(null)

function queryString(value: unknown): string {
  return Array.isArray(value) ? String(value[0] || '') : String(value || '')
}

function queryNumber(value: unknown, fallback: number): number {
  const num = Number(queryString(value))
  return Number.isFinite(num) && num > 0 ? num : fallback
}

const page = ref(queryNumber(route.query.page, 1))
const pageSize = ref(queryNumber(route.query.page_size, 12))

function normalizeQAType(value: unknown): string {
  const text = queryString(value)
  const map: Record<string, string> = {
    经验: 'experience',
    经验分享: 'experience',
    缁忛獙: 'experience',
    缁忛獙鍒嗕韩: 'experience',
    提问: 'question',
    提问求助: 'question',
    鎻愰棶: 'question',
    鎻愰棶姹傚姪: 'question',
  }
  return map[text] || text
}

const searchForm = reactive({
  keyword: queryString(route.query.keyword),
  type: normalizeQAType(route.query.type),
  category: queryString(route.query.category),
})

const typeOptions = [
  { value: '', label: '全部' },
  { value: 'experience', label: '经验分享' },
  { value: 'question', label: '提问求助' },
]

const categoryOptions = [
  { value: '', label: '全部' },
  { value: 'risk', label: '路线攻略' },
  { value: 'clothing', label: '装备评测' },
  { value: 'emergency', label: '安全须知' },
  { value: 'beginner', label: '营地推荐' },
  { value: 'maintenance', label: '路餐分享' },
  { value: 'team', label: '其他' },
]

async function fetchData() {
  loading.value = true
  try {
    const res = await getQAList({
      page: page.value,
      page_size: pageSize.value,
      keyword: searchForm.keyword || undefined,
      type: searchForm.type || undefined,
      category: searchForm.category || undefined,
    })
    list.value = res.data?.data?.list || []
    total.value = res.data?.data?.total || 0
  } catch (e: any) {
    list.value = []
    total.value = 0
    ElMessage.error(e.response?.data?.msg || e.message || '加载问答列表失败')
  } finally {
    loading.value = false
  }
}

watch(
  () => [route.query.keyword, route.query.type, route.query.category, route.query.page, route.query.page_size],
  ([keyword, type, category, nextPage, nextPageSize]) => {
    searchForm.keyword = queryString(keyword)
    searchForm.type = normalizeQAType(type)
    searchForm.category = queryString(category)
    page.value = queryNumber(nextPage, 1)
    pageSize.value = queryNumber(nextPageSize, 12)
    fetchData()
  },
  { immediate: true },
)

function handleSearch() {
  page.value = 1
  router.replace({
    query: {
      keyword: searchForm.keyword || undefined,
      type: searchForm.type || undefined,
      category: searchForm.category || undefined,
      page: 1,
      page_size: pageSize.value,
    },
  })
}

function handleReset() {
  Object.assign(searchForm, { keyword: '', type: '', category: '' })
  page.value = 1
  router.replace({ query: { page_size: pageSize.value } })
}

function handlePageChange(val: number) {
  router.replace({ query: { ...route.query, page: val, page_size: pageSize.value } })
}

function handleSizeChange(val: number) {
  router.replace({ query: { ...route.query, page: 1, page_size: val } })
}

function goToDetail(id: number | string) {
  router.push(`/qa/${id}`)
}

function openPrivateMessage(item: Record<string, any>) {
  if (!authStore.isLoggedIn) {
    ElMessage.warning('请先登录')
    router.push({ path: '/login', query: { redirect: route.fullPath } })
    return
  }
  const userId = Number(item.author_id || item.user_id || 0)
  if (!userId || userId === authStore.user?.id) return
  messageTarget.value = {
    user_id: userId,
    username: item.username,
    avatar: item.avatar,
  }
  messageDialogVisible.value = true
}

function goToPost() {
  router.push('/qa/post')
}
</script>

<template>
  <div class="qa-page">
    <div class="page-header">
      <h1 class="page-title">问答</h1>
      <el-button type="primary" @click="goToPost">
        <el-icon><Plus /></el-icon> 发布内容
      </el-button>
    </div>

    <el-card class="filter-card" shadow="never">
      <el-form :model="searchForm" inline class="filter-form" @keydown.enter="handleSearch">
        <el-form-item label="关键词">
          <el-input v-model="searchForm.keyword" placeholder="搜索标题或内容" clearable />
        </el-form-item>
        <el-form-item label="类型">
          <el-select v-model="searchForm.type" placeholder="全部" clearable>
            <el-option v-for="opt in typeOptions" :key="opt.value" :label="opt.label" :value="opt.value" />
          </el-select>
        </el-form-item>
        <el-form-item label="分类">
          <el-select v-model="searchForm.category" placeholder="全部" clearable>
            <el-option v-for="opt in categoryOptions" :key="opt.value" :label="opt.label" :value="opt.value" />
          </el-select>
        </el-form-item>
        <el-form-item>
          <el-button type="primary" @click="handleSearch">
            <el-icon><Search /></el-icon> 搜索
          </el-button>
          <el-button @click="handleReset">重置</el-button>
        </el-form-item>
      </el-form>
    </el-card>

    <div v-loading="loading" class="results-area">
      <el-card v-for="item in list" :key="item.id" class="qa-card" shadow="hover" @click="goToDetail(item.id)">
        <div class="qa-author-block">
          <el-avatar class="clickable-avatar" :size="50" :src="item.avatar || ''" @click.stop="openPrivateMessage(item)">
            <el-icon><User /></el-icon>
          </el-avatar>
          <span class="qa-author-name">{{ item.username || '匿名用户' }}</span>
        </div>

        <div class="qa-card-body">
          <div class="qa-topline">
            <div class="qa-meta-left">
              <el-tag size="small" :type="item.type === 'experience' ? 'success' : 'warning'" effect="plain">
                {{ item.type_label || getQATypeLabel(item.type) }}
              </el-tag>
              <el-tag v-if="item.category" size="small" type="info" effect="plain">
                {{ item.category_label || getQACategoryLabel(item.category) }}
              </el-tag>
            </div>
            <span class="qa-author">{{ item.username || '匿名用户' }}</span>
          </div>

          <h4 class="qa-title">{{ item.title }}</h4>
          <p class="qa-excerpt">{{ item.excerpt || item.content }}</p>

          <div class="qa-stats">
            <span><LikeIcon class="metric-like-icon" /> {{ item.likes_count || item.likes || 0 }}</span>
            <span><el-icon><ChatDotRound /></el-icon> {{ item.replies_count || 0 }}</span>
            <span><el-icon><View /></el-icon> {{ item.views || 0 }}</span>
            <span>{{ item.created_at || '' }}</span>
          </div>
        </div>
      </el-card>

      <el-empty v-if="!loading && list.length === 0" description="暂无内容" />

      <AppPagination
        v-if="total > 0"
        :current-page="page"
        :page-size="pageSize"
        :total="total"
        :page-sizes="[6, 12, 24, 48]"
        @update:current-page="handlePageChange"
        @update:page-size="handleSizeChange"
      />
    </div>
    <PrivateMessageDialog v-model="messageDialogVisible" :target-user="messageTarget" />
  </div>
</template>

<style scoped>
.qa-page {
  padding-bottom: 40px;
}

.page-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 20px;
}

.page-title {
  font-size: 30px;
  font-weight: 800;
  margin: 0;
  color: #222;
}

.filter-card {
  margin-bottom: 24px;
  border-radius: 8px;
}

.results-area {
  min-height: 200px;
}

.qa-card {
  margin-bottom: 16px;
  cursor: pointer;
  border-radius: 8px;
}

.qa-card :deep(.el-card__body) {
  display: flex;
  gap: 16px;
  align-items: flex-start;
}

.qa-card-body {
  flex: 1;
  min-width: 0;
}

.qa-author-block {
  width: 64px;
  flex: 0 0 64px;
  display: grid;
  justify-items: center;
  gap: 6px;
}

.qa-author-name {
  max-width: 64px;
  color: #666;
  font-size: 12px;
  line-height: 1.2;
  text-align: center;
  word-break: break-word;
}

.clickable-avatar {
  cursor: pointer;
}

.qa-topline {
  display: flex;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 10px;
  align-items: center;
}

.qa-meta-left {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
}

.qa-author {
  display: none;
  color: #777;
  font-size: 14px;
  white-space: nowrap;
}

.qa-title {
  margin: 0 0 8px;
  font-size: 18px;
  color: #222;
}

.qa-excerpt {
  margin: 0 0 12px;
  color: #666;
  line-height: 1.7;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}

.qa-stats {
  display: flex;
  gap: 18px;
  color: #999;
  font-size: 14px;
  flex-wrap: wrap;
}

.qa-stats span {
  display: inline-flex;
  align-items: center;
  gap: 4px;
}

.metric-like-icon {
  color: #777;
  font-size: 15px;
}

</style>
