<script setup lang="ts">
import { reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { Calendar, Clock, Location, Plus, Search, Sort, View } from '@element-plus/icons-vue'
import AppPagination from '../components/AppPagination.vue'
import FavoriteIcon from '../components/FavoriteIcon.vue'
import LikeIcon from '../components/LikeIcon.vue'
import { getRoutes } from '../api/modules/routes'
import { firstImage, getDifficultyLabel, getDifficultyType, getRouteCategoryLabel, uniqueById } from '../utils'
import type { Route as RouteItem } from '../types'

const router = useRouter()
const route = useRoute()
const loading = ref(false)
const list = ref<RouteItem[]>([])
const total = ref(0)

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
  category: queryString(route.query.category),
  region: queryString(route.query.region),
  difficulty: queryString(route.query.difficulty),
  season: queryString(route.query.season),
  sort: queryString(route.query.sort) || 'recommended',
})

const sortOptions = [
  { value: 'recommended', label: '综合推荐' },
  { value: 'latest', label: '最新发布' },
  { value: 'updated', label: '最近更新' },
  { value: 'popular', label: '热度最高' },
  { value: 'favorites', label: '收藏最多' },
  { value: 'distance_asc', label: '距离最短' },
  { value: 'difficulty', label: '难度从低到高' },
]

const categoryOptions = [
  { value: '', label: '全部' },
  { value: 'short', label: '短途休闲' },
  { value: 'day_hike', label: '一日登山' },
  { value: 'heavy', label: '重装穿越' },
  { value: 'camping', label: '露营长线' },
]

const difficultyOptions = [
  { value: '', label: '全部' },
  { value: 'easy', label: '简单' },
  { value: 'medium', label: '中等' },
  { value: 'hard', label: '困难' },
]

const regionOptions = [
  { value: '', label: '全部' },
  { value: '华北', label: '华北' },
  { value: '华东', label: '华东' },
  { value: '华南', label: '华南' },
  { value: '华中', label: '华中' },
  { value: '东北', label: '东北' },
  { value: '西北', label: '西北' },
  { value: '西南', label: '西南' },
  { value: '北京', label: '北京' },
  { value: '浙江', label: '浙江' },
  { value: '四川', label: '四川' },
  { value: '云南', label: '云南' },
  { value: '江西', label: '江西' },
  { value: '安徽', label: '安徽' },
]

const seasonOptions = [
  { value: '', label: '全部' },
  { value: '春', label: '春' },
  { value: '夏', label: '夏' },
  { value: '秋', label: '秋' },
  { value: '冬', label: '冬' },
  { value: '全年', label: '全年' },
]

async function fetchData() {
  loading.value = true
  try {
    const res = await getRoutes({
      page: page.value,
      page_size: pageSize.value,
      keyword: searchForm.keyword || undefined,
      category: searchForm.category || undefined,
      region: searchForm.region || undefined,
      difficulty: searchForm.difficulty || undefined,
      season: searchForm.season || undefined,
      sort: searchForm.sort,
    })
    list.value = uniqueById(res.data?.data?.list || []) as RouteItem[]
    total.value = res.data?.data?.total || 0
  } catch (e: any) {
    list.value = []
    ElMessage.error(e.response?.data?.msg || e.message || '加载路线失败')
  } finally {
    loading.value = false
  }
}

watch(
  () => [
    route.query.keyword,
    route.query.category,
    route.query.region,
    route.query.difficulty,
    route.query.season,
    route.query.sort,
    route.query.page,
    route.query.page_size,
  ],
  ([keyword, category, region, difficulty, season, sort, nextPage, nextPageSize]) => {
    searchForm.keyword = queryString(keyword)
    searchForm.category = queryString(category)
    searchForm.region = queryString(region)
    searchForm.difficulty = queryString(difficulty)
    searchForm.season = queryString(season)
    searchForm.sort = queryString(sort) || 'recommended'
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
      category: searchForm.category || undefined,
      region: searchForm.region || undefined,
      difficulty: searchForm.difficulty || undefined,
      season: searchForm.season || undefined,
      sort: searchForm.sort,
      page: 1,
      page_size: pageSize.value,
    },
  })
}

function handleReset() {
  Object.assign(searchForm, { keyword: '', category: '', region: '', difficulty: '', season: '', sort: 'recommended' })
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
  router.push(`/routes/${id}`)
}
</script>

<template>
  <div class="route-list-page">
    <div class="page-header">
      <h1 class="page-title">路线探索</h1>
      <el-button type="primary" @click="router.push('/routes/post')">
        <el-icon><Plus /></el-icon>
        发布路线
      </el-button>
    </div>

    <el-card class="filter-card" shadow="never">
      <el-form :model="searchForm" inline @keydown.enter="handleSearch">
        <el-form-item label="关键词">
          <el-input v-model="searchForm.keyword" placeholder="搜索路线名称..." clearable />
        </el-form-item>
        <el-form-item label="分类">
          <el-select v-model="searchForm.category" placeholder="全部" clearable>
            <el-option v-for="opt in categoryOptions" :key="opt.value" :label="opt.label" :value="opt.value" />
          </el-select>
        </el-form-item>
        <el-form-item label="地区">
          <el-select v-model="searchForm.region" placeholder="全部" clearable filterable allow-create default-first-option>
            <el-option v-for="opt in regionOptions" :key="opt.value" :label="opt.label" :value="opt.value" />
          </el-select>
        </el-form-item>
        <el-form-item label="难度">
          <el-select v-model="searchForm.difficulty" placeholder="全部" clearable>
            <el-option v-for="opt in difficultyOptions" :key="opt.value" :label="opt.label" :value="opt.value" />
          </el-select>
        </el-form-item>
        <el-form-item label="季节">
          <el-select v-model="searchForm.season" placeholder="全部" clearable filterable allow-create default-first-option>
            <el-option v-for="opt in seasonOptions" :key="opt.value" :label="opt.label" :value="opt.value" />
          </el-select>
        </el-form-item>
        <el-form-item label="排序">
          <el-select v-model="searchForm.sort" style="width: 150px" @change="handleSearch">
            <el-option v-for="opt in sortOptions" :key="opt.value" :label="opt.label" :value="opt.value" />
          </el-select>
        </el-form-item>
        <el-form-item>
          <el-button type="primary" @click="handleSearch">
            <el-icon><Search /></el-icon>
            搜索
          </el-button>
          <el-button @click="handleReset">重置</el-button>
        </el-form-item>
      </el-form>
      <div class="quick-filters" aria-label="快捷筛选">
        <span class="quick-label">快速找路线</span>
        <el-button size="small" plain @click="searchForm.difficulty = 'easy'; handleSearch()">新手友好</el-button>
        <el-button size="small" plain @click="searchForm.category = 'short'; handleSearch()">周末短途</el-button>
        <el-button size="small" plain @click="searchForm.category = 'camping'; handleSearch()">露营长线</el-button>
        <el-button size="small" plain @click="searchForm.season = '全年'; handleSearch()">全年可走</el-button>
      </div>
    </el-card>

    <div v-loading="loading" class="results-area">
      <el-row :gutter="20">
        <el-col v-for="item in list" :key="item.id" :xs="24" :sm="12" :md="8" :lg="8">
          <el-card class="route-card" shadow="hover" :body-style="{ padding: '0' }" @click="goToDetail(item.id)">
            <el-image :src="firstImage(item.images || item.cover_image || item.cover)" fit="cover" class="card-cover" />
            <div class="card-body">
              <h4 class="card-title">{{ item.title || item.name }}</h4>
              <div class="card-tags">
                <el-tag v-if="item.category" size="small" type="primary" effect="plain">{{ getRouteCategoryLabel(item.category) }}</el-tag>
                <el-tag v-if="item.difficulty" size="small" :type="getDifficultyType(item.difficulty)" effect="plain">
                  {{ getDifficultyLabel(item.difficulty) }}
                </el-tag>
                <el-tag v-if="item.region" size="small" type="info" effect="plain">
                  <el-icon><Location /></el-icon>
                  {{ item.region }}
                </el-tag>
                <el-tag v-if="item.season" size="small" type="success" effect="plain">
                  <el-icon><Calendar /></el-icon>
                  {{ item.season }}
                </el-tag>
              </div>
              <div class="card-meta">
                <span v-if="item.distance">距离 {{ item.distance }}km</span>
                <span v-if="item.elevation">爬升 {{ item.elevation }}m</span>
                <span v-if="item.estimated_duration_hours"><el-icon><Clock /></el-icon>{{ item.estimated_duration_hours }}小时</span>
                <span class="metric like-metric">
                  <LikeIcon />
                  {{ item.likes_count || item.likes || 0 }}
                </span>
                <span class="metric favorite-metric">
                  <FavoriteIcon />
                  {{ item.favorites_count || 0 }}
                </span>
                <span class="metric">
                  <el-icon><View /></el-icon>
                  {{ item.views || 0 }}
                </span>
              </div>
              <div class="card-freshness">
                <el-icon><Sort /></el-icon>
                {{ item.updated_at ? `更新于 ${item.updated_at.slice(0, 10)}` : '信息持续完善中' }}
                <span v-if="item.completeness_score && item.completeness_score >= 80" class="complete-mark">信息完整</span>
              </div>
            </div>
          </el-card>
        </el-col>
      </el-row>

      <el-empty v-if="!loading && list.length === 0" description="暂无路线数据" />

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
  </div>
</template>

<style scoped>
.route-list-page {
  padding-bottom: 40px;
}

.page-title {
  font-size: 30px;
  font-weight: 800;
  margin: 0;
  color: #222;
}

.page-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 20px;
}

.filter-card {
  margin-bottom: 24px;
  border-radius: 8px;
}

.quick-filters {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
  padding-top: 2px;
}

.quick-label {
  color: #7b8491;
  font-size: 13px;
}

.results-area {
  min-height: 200px;
}

.route-card {
  cursor: pointer;
  margin-bottom: 20px;
  border-radius: 8px;
  overflow: hidden;
  transition: transform 0.2s;
}

.route-card:hover {
  transform: translateY(-4px);
}

.card-cover {
  width: 100%;
  height: 210px;
  object-fit: cover;
}

.card-body {
  padding: 16px;
}

.card-title {
  margin: 0 0 10px;
  font-size: 18px;
  font-weight: 700;
  color: #333;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.card-tags,
.card-meta {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
}

.card-tags {
  margin-bottom: 12px;
}

.card-tags :deep(.el-tag__content) {
  display: inline-flex;
  align-items: center;
  gap: 4px;
}

.card-meta {
  align-items: center;
  font-size: 13px;
  color: #888;
}

.metric {
  display: inline-flex;
  align-items: center;
  gap: 3px;
}

.metric .el-icon {
  color: inherit;
}

.card-freshness {
  display: flex;
  align-items: center;
  gap: 4px;
  margin-top: 10px;
  color: #9aa1ab;
  font-size: 12px;
}

.complete-mark {
  color: #2f8f62;
  margin-left: auto;
}

</style>
