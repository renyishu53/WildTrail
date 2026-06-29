<script setup lang="ts">
import { reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { Calendar, Plus, Search, Collection, View } from '@element-plus/icons-vue'
import AppPagination from '../components/AppPagination.vue'
import LikeIcon from '../components/LikeIcon.vue'
import { getBuddies, createBuddy } from '../api/modules/buddy'
import { useAuthStore } from '../stores/auth'
import { getFitnessLevelLabel, getBuddyStatusLabel, uniqueById } from '../utils'

const router = useRouter()
const route = useRoute()
const authStore = useAuthStore()
const loading = ref(false)
const list = ref<Array<Record<string, any>>>([])
const total = ref(0)
const dialogVisible = ref(false)
const submitting = ref(false)

function queryString(value: unknown): string {
  return Array.isArray(value) ? String(value[0] || '') : String(value || '')
}

function queryNumber(value: unknown, fallback: number): number {
  const num = Number(queryString(value))
  return Number.isFinite(num) && num > 0 ? num : fallback
}

const page = ref(queryNumber(route.query.page, 1))
const pageSize = ref(queryNumber(route.query.page_size, 12))

const searchForm = reactive({
  keyword: queryString(route.query.keyword),
  fitness_level: queryString(route.query.fitness_level),
})

const postForm = reactive({
  route_id: '',
  custom_route: '',
  departure_date: '',
  fitness_level: '',
  recruit_count: 1,
  description: '',
})

const fitnessOptions = [
  { value: '', label: '全部' },
  { value: 'beginner', label: '轻松休闲' },
  { value: 'medium', label: '中等强度' },
  { value: 'intense', label: '高强度挑战' },
]

async function fetchData() {
  loading.value = true
  try {
    const res = await getBuddies({
      page: page.value,
      page_size: pageSize.value,
      keyword: searchForm.keyword || undefined,
      fitness_level: searchForm.fitness_level || undefined,
    })
    list.value = uniqueById(res.data?.data?.list || []) as Array<Record<string, any>>
    total.value = res.data?.data?.total || 0
  } catch (e: any) {
    list.value = []
    ElMessage.error(e.response?.data?.msg || e.message || '加载搭子列表失败')
  } finally {
    loading.value = false
  }
}

watch(
  () => [route.query.keyword, route.query.fitness_level, route.query.page, route.query.page_size],
  ([keyword, fitness, nextPage, nextPageSize]) => {
    searchForm.keyword = queryString(keyword)
    searchForm.fitness_level = queryString(fitness)
    page.value = queryNumber(nextPage, 1)
    pageSize.value = queryNumber(nextPageSize, 12)
    fetchData()
  },
  { immediate: true },
)

watch(
  () => route.query.action,
  (action) => {
    if (action === 'post') {
      openPostDialog()
      const { action: _action, ...rest } = route.query
      router.replace({ query: rest })
    }
  },
  { immediate: true },
)

function handleSearch() {
  page.value = 1
  router.replace({
    query: {
      keyword: searchForm.keyword || undefined,
      fitness_level: searchForm.fitness_level || undefined,
      page: 1,
      page_size: pageSize.value,
    },
  })
}

function handleReset() {
  Object.assign(searchForm, { keyword: '', fitness_level: '' })
  page.value = 1
  router.replace({ query: { page_size: pageSize.value } })
}

function handlePageChange(val: number) {
  router.replace({ query: { ...route.query, page: val, page_size: pageSize.value } })
}

function handleSizeChange(val: number) {
  router.replace({ query: { ...route.query, page: 1, page_size: val } })
}

function openPostDialog() {
  if (!authStore.isLoggedIn) {
    ElMessage.warning('请先登录')
    router.push('/login')
    return
  }
  Object.assign(postForm, {
    route_id: '',
    custom_route: '',
    departure_date: '',
    fitness_level: '',
    recruit_count: 1,
    description: '',
  })
  dialogVisible.value = true
}

async function handlePost() {
  if (!postForm.departure_date || !postForm.fitness_level) {
    ElMessage.warning('请填写出发日期和体能要求')
    return
  }
  submitting.value = true
  try {
    const res = await createBuddy({
      ...postForm,
      route_id: postForm.route_id ? Number(postForm.route_id) : null,
    })
    ElMessage.success(res.data?.msg || '发布成功')
    dialogVisible.value = false
    fetchData()
  } catch (e: any) {
    ElMessage.error(e.response?.data?.msg || e.message || '发布失败')
  } finally {
    submitting.value = false
  }
}

function goToDetail(id: number | string) {
  router.push(`/buddy/${id}`)
}
</script>

<template>
  <div class="buddy-page">
    <div class="page-header">
      <h1 class="page-title">找搭子</h1>
      <el-button type="primary" @click="openPostDialog">
        <el-icon><Plus /></el-icon> 发布招募
      </el-button>
    </div>

    <el-card class="filter-card" shadow="never">
      <el-form :model="searchForm" inline @keydown.enter="handleSearch">
        <el-form-item label="关键词">
          <el-input v-model="searchForm.keyword" placeholder="搜索路线或描述..." clearable />
        </el-form-item>
        <el-form-item label="体能要求">
          <el-select v-model="searchForm.fitness_level" placeholder="全部" clearable>
            <el-option v-for="opt in fitnessOptions" :key="opt.value" :label="opt.label" :value="opt.value" />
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
      <el-row :gutter="20">
        <el-col v-for="item in list" :key="item.id" :xs="24" :sm="12" :md="8" :lg="8">
          <el-card class="buddy-card" shadow="hover" @click="goToDetail(item.id)">
          <div class="date-badge">
            <el-icon><Calendar /></el-icon>
            <span>{{ item.departure_date || item.date || '待定' }}</span>
          </div>
          <h4>{{ item.route_name || item.custom_route || '自由路线' }}</h4>
          <div class="buddy-tags">
            <el-tag v-if="item.fitness_level" size="small" effect="plain">
              {{ getFitnessLevelLabel(item.fitness_level) }}
            </el-tag>
            <span class="recruit-info">已通过 {{ item.recruited_count || 0 }} 人</span>
            <span class="recruit-info">剩余 {{ item.recruit_count || 0 }} 人</span>
            <span class="recruit-info">申请 {{ item.applicant_count || 0 }} 人</span>
          </div>
          <el-tag :type="item.status === 'recruiting' ? 'success' : 'info'" size="small" class="status-tag">
            {{ getBuddyStatusLabel(item.status) }}
          </el-tag>
          <p v-if="item.description" class="card-desc">{{ item.description }}</p>
          <div class="buddy-stats">
            <span class="stat-item">
              <LikeIcon class="metric-like-icon" />
              {{ item.likes ?? 0 }}
            </span>
            <span class="stat-item">
              <el-icon><Collection /></el-icon>
              {{ item.favorites_count ?? 0 }}
            </span>
            <span class="stat-item">
              <el-icon><View /></el-icon>
              {{ item.views ?? 0 }}
            </span>
          </div>
        </el-card>
        </el-col>
      </el-row>

      <el-empty v-if="!loading && list.length === 0" description="暂无搭子招募" />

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

    <el-dialog v-model="dialogVisible" title="发布搭子招募" width="520px" destroy-on-close>
      <el-form :model="postForm" label-position="top">
        <el-form-item label="关联路线 ID">
          <el-input v-model="postForm.route_id" placeholder="可选，填写路线 ID" />
        </el-form-item>
        <el-form-item label="自定义路线">
          <el-input v-model="postForm.custom_route" placeholder="例如：武功山反穿" />
        </el-form-item>
        <el-form-item label="出发日期" required>
          <el-date-picker v-model="postForm.departure_date" type="date" value-format="YYYY-MM-DD" style="width: 100%" />
        </el-form-item>
        <el-form-item label="体能要求" required>
          <el-select v-model="postForm.fitness_level" placeholder="请选择" style="width: 100%">
            <el-option v-for="opt in fitnessOptions.slice(1)" :key="opt.value" :label="opt.label" :value="opt.value" />
          </el-select>
        </el-form-item>
        <el-form-item label="招募人数">
          <el-input-number v-model="postForm.recruit_count" :min="1" :max="10" />
        </el-form-item>
        <el-form-item label="描述">
          <el-input v-model="postForm.description" type="textarea" :rows="3" placeholder="说明行程计划、集合时间、装备要求等" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="submitting" @click="handlePost">发布</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<style scoped>
.buddy-page {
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

.buddy-card {
  cursor: pointer;
  margin-bottom: 20px;
  position: relative;
  border-radius: 8px;
  transition: transform 0.2s;
}

.buddy-card:hover {
  transform: translateY(-4px);
}

.date-badge {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 18px;
  font-weight: 700;
  color: #16834a;
  margin-bottom: 10px;
}

.buddy-card h4 {
  margin: 0 0 12px;
  font-size: 17px;
  font-weight: 700;
  color: #333;
}

.buddy-tags {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-bottom: 10px;
}

.recruit-info {
  font-size: 14px;
  color: #666;
}

.status-tag {
  position: absolute;
  top: 16px;
  right: 16px;
}

.card-desc {
  margin: 10px 0 0;
  font-size: 14px;
  color: #888;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.buddy-stats {
  display: flex;
  gap: 16px;
  margin-top: 10px;
  padding-top: 10px;
  border-top: 1px solid #f0f0f0;
}

.stat-item {
  display: flex;
  align-items: center;
  gap: 4px;
  font-size: 13px;
  color: #999;
}

.stat-item .el-icon {
  font-size: 14px;
}

</style>
