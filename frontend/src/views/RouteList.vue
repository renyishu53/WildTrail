<script setup lang="ts">
import { reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { Search } from '@element-plus/icons-vue'
import { getRoutes } from '../api/modules/routes'
import { firstImage, getDifficultyLabel, getDifficultyType, getRouteCategoryLabel, uniqueByFields, uniqueById } from '../utils'

const router = useRouter()
const route = useRoute()
const loading = ref(false)
const list = ref<Array<Record<string, any>>>([])
const total = ref(0)
const page = ref(1)
const pageSize = ref(12)

function queryString(value: unknown): string {
  return Array.isArray(value) ? String(value[0] || '') : String(value || '')
}

const searchForm = reactive({
  keyword: queryString(route.query.keyword),
  category: queryString(route.query.category),
  region: queryString(route.query.region),
  difficulty: queryString(route.query.difficulty),
  season: queryString(route.query.season),
})

const categoryOptions = [
  { value: '', label: 'All' },
  { value: 'short', label: 'Short Trip' },
  { value: 'day_hike', label: 'Day Hike' },
  { value: 'heavy', label: 'Heavy Trek' },
  { value: 'camping', label: 'Camping' },
]

const difficultyOptions = [
  { value: '', label: 'All' },
  { value: 'easy', label: 'Easy' },
  { value: 'medium', label: 'Medium' },
  { value: 'hard', label: 'Hard' },
]

const seasonOptions = [
  { value: '', label: 'All' },
  { value: '春', label: 'Spring' },
  { value: '夏', label: 'Summer' },
  { value: '秋', label: 'Autumn' },
  { value: '冬', label: 'Winter' },
  { value: '全年', label: 'All Year' },
]

const regionOptions = [
  { value: '', label: 'All' },
  { value: '华北', label: 'North China' },
  { value: '华东', label: 'East China' },
  { value: '华南', label: 'South China' },
  { value: '华中', label: 'Central China' },
  { value: '东北', label: 'Northeast' },
  { value: '西北', label: 'Northwest' },
  { value: '西南', label: 'Southwest' },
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
    })
    list.value = uniqueByFields(
      uniqueById(res.data?.data?.list || []),
      ['title', 'name', 'region', 'distance', 'elevation'],
    ) as Array<Record<string, any>>
    total.value = res.data?.data?.total || 0
  } catch (e: any) {
    list.value = []
    ElMessage.error(e.response?.data?.msg || e.message || 'Failed to load routes')
  } finally {
    loading.value = false
  }
}

watch(
  () => [route.query.keyword, route.query.category, route.query.region, route.query.difficulty, route.query.season],
  ([keyword, category, region, difficulty, season]) => {
    searchForm.keyword = queryString(keyword)
    searchForm.category = queryString(category)
    searchForm.region = queryString(region)
    searchForm.difficulty = queryString(difficulty)
    searchForm.season = queryString(season)
    page.value = 1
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
    },
  })
}

function handleReset() {
  Object.assign(searchForm, { keyword: '', category: '', region: '', difficulty: '', season: '' })
  page.value = 1
  router.replace({ query: {} })
}

function handlePageChange(val: number) {
  page.value = val
  fetchData()
}

function goToDetail(id: number | string) {
  router.push(`/routes/${id}`)
}
</script>

<template>
  <div class="route-list-page">
    <h1 class="page-title">Route Explorer</h1>

    <el-card class="filter-card" shadow="never">
      <el-form :model="searchForm" inline @keydown.enter="handleSearch">
        <el-form-item label="Keyword">
          <el-input v-model="searchForm.keyword" placeholder="Search route name..." clearable />
        </el-form-item>
        <el-form-item label="Category">
          <el-select v-model="searchForm.category" placeholder="All" clearable>
            <el-option v-for="opt in categoryOptions" :key="opt.value" :label="opt.label" :value="opt.value" />
          </el-select>
        </el-form-item>
        <el-form-item label="Region">
          <el-select v-model="searchForm.region" placeholder="All" clearable filterable allow-create default-first-option>
            <el-option v-for="opt in regionOptions" :key="opt.value" :label="opt.label" :value="opt.value" />
          </el-select>
        </el-form-item>
        <el-form-item label="Difficulty">
          <el-select v-model="searchForm.difficulty" placeholder="All" clearable>
            <el-option v-for="opt in difficultyOptions" :key="opt.value" :label="opt.label" :value="opt.value" />
          </el-select>
        </el-form-item>
        <el-form-item label="Season">
          <el-select v-model="searchForm.season" placeholder="All" clearable filterable allow-create default-first-option>
            <el-option v-for="opt in seasonOptions" :key="opt.value" :label="opt.label" :value="opt.value" />
          </el-select>
        </el-form-item>
        <el-form-item>
          <el-button type="primary" @click="handleSearch">
            <el-icon><Search /></el-icon>
            Search
          </el-button>
          <el-button @click="handleReset">Reset</el-button>
        </el-form-item>
      </el-form>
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
              </div>
              <div class="card-meta">
                <span v-if="item.distance">Distance {{ item.distance }}km</span>
                <span v-if="item.elevation">Elevation {{ item.elevation }}m</span>
                <span>Likes {{ item.likes_count || item.likes || 0 }}</span>
                <span>Favorites {{ item.favorites_count || 0 }}</span>
                <span>Views {{ item.views || 0 }}</span>
              </div>
            </div>
          </el-card>
        </el-col>
      </el-row>

      <el-empty v-if="!loading && list.length === 0" description="No route data" />

      <div v-if="total > pageSize" class="pagination-wrap">
        <el-pagination
          v-model:current-page="page"
          :page-size="pageSize"
          :total="total"
          layout="prev, pager, next, total"
          @current-change="handlePageChange"
        />
      </div>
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
  margin: 0 0 20px;
  color: #222;
}

.filter-card {
  margin-bottom: 24px;
  border-radius: 8px;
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
  height: 190px;
  object-fit: cover;
}

.card-body {
  padding: 16px;
}

.card-title {
  margin: 0 0 10px;
  font-size: 17px;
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

.card-meta {
  font-size: 13px;
  color: #888;
}

.pagination-wrap {
  display: flex;
  justify-content: center;
  margin-top: 30px;
}
</style>
