<script setup lang="ts">
import { ref, reactive, onMounted, watch } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { getProducts } from '../api/modules/products'
import { ElMessage } from 'element-plus'
import AppPagination from '../components/AppPagination.vue'
import { firstImage, getProductCategoryLabel, uniqueById } from '../utils'
import type { Product } from '../types'

const router = useRouter()
const route = useRoute()

const loading = ref<boolean>(false)
const list = ref<Product[]>([])
const total = ref<number>(0)

function queryString(value: unknown): string {
  return Array.isArray(value) ? value[0] || '' : String(value || '')
}

function queryNumber(value: unknown, fallback: number): number {
  const num = Number(queryString(value))
  return Number.isFinite(num) && num > 0 ? num : fallback
}

const page = ref<number>(queryNumber(route.query.page, 1))
const pageSize = ref<number>(queryNumber(route.query.page_size, 12))

const searchForm = reactive({
  keyword: queryString(route.query.keyword),
  category: queryString(route.query.category),
  priceMin: '',
  priceMax: '',
})

watch(
  () => [route.query.keyword, route.query.category, route.query.page, route.query.page_size],
  ([keyword, category, nextPage, nextPageSize]) => {
    searchForm.keyword = queryString(keyword)
    searchForm.category = queryString(category)
    page.value = queryNumber(nextPage, 1)
    pageSize.value = queryNumber(nextPageSize, 12)
    fetchData()
  },
  { immediate: true }
)

const categoryOptions = [
  { value: '', label: '全部' },
  { value: 'clothing', label: '速干服饰' },
  { value: 'protection', label: '登山护具' },
  { value: 'camping', label: '露营配件' },
  { value: 'food', label: '路餐零食' },
]

async function fetchData() {
  loading.value = true
  try {
    const params = {
      page: page.value,
      page_size: pageSize.value,
      keyword: searchForm.keyword || undefined,
      category: searchForm.category || undefined,
      min_price: searchForm.priceMin ? Number(searchForm.priceMin) : undefined,
      max_price: searchForm.priceMax ? Number(searchForm.priceMax) : undefined,
    }
    const res = await getProducts(params)
    list.value = uniqueById(res.data?.data?.list || []) as Product[]
    total.value = res.data?.data?.total || 0
  } catch (e: any) {
    ElMessage.error(e.response?.data?.msg || e.message || '加载装备列表失败')
    list.value = []
  } finally {
    loading.value = false
  }
}

function handleSearch() {
  page.value = 1
  router.replace({ query: {
    keyword: searchForm.keyword || undefined,
    category: searchForm.category || undefined,
    page: 1,
    page_size: pageSize.value,
  } })
}

function handleReset() {
  Object.assign(searchForm, { keyword: '', category: '', priceMin: '', priceMax: '' })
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
  router.push(`/products/${id}`)
}

onMounted(() => {
  // Initial fetch handled by watch with immediate:true
})
</script>

<template>
  <div class="product-list-page">
    <h1 class="page-title">装备商城</h1>

    <!-- Search & Filter -->
    <el-card class="filter-card" shadow="never">
      <el-form :model="searchForm" inline @keydown.enter="handleSearch">
        <el-form-item label="关键词">
          <el-input v-model="searchForm.keyword" placeholder="搜索装备..." clearable />
        </el-form-item>
        <el-form-item label="分类">
          <el-select v-model="searchForm.category" placeholder="选择分类" clearable>
            <el-option v-for="opt in categoryOptions" :key="opt.value" :label="opt.label" :value="opt.value" />
          </el-select>
        </el-form-item>
        <el-form-item label="价格区间">
          <el-input v-model="searchForm.priceMin" placeholder="最低价" style="width: 100px" />
          <span style="margin: 0 6px; color: #999">—</span>
          <el-input v-model="searchForm.priceMax" placeholder="最高价" style="width: 100px" />
        </el-form-item>
        <el-form-item>
          <el-button type="primary" @click="handleSearch">
            <el-icon><Search /></el-icon> 搜索
          </el-button>
          <el-button @click="handleReset">重置</el-button>
        </el-form-item>
      </el-form>
    </el-card>

    <!-- Results -->
    <div v-loading="loading" class="results-area">
      <el-row :gutter="20">
        <el-col v-for="item in list" :key="item.id" :xs="24" :sm="12" :md="8" :lg="6">
          <el-card class="product-card" shadow="hover" @click="goToDetail(item.id)" :body-style="{ padding: '0' }">
            <el-image
              :src="firstImage(item.images || item.image || item.cover)"
              fit="cover"
              class="card-cover"
            />
            <div class="card-body">
              <h4>{{ item.name }}</h4>
              <p class="price">
                <span class="symbol">￥</span>{{ item.price }}
              </p>
              <el-tag v-if="item.category" size="small" effect="plain">{{ getProductCategoryLabel(item.category) }}</el-tag>
            </div>
          </el-card>
        </el-col>
      </el-row>

      <el-empty v-if="!loading && list.length === 0" description="暂无装备数据" />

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
.product-list-page {
  padding-bottom: 40px;
}

.page-title {
  font-size: 26px;
  font-weight: 700;
  margin: 0 0 20px;
  color: #333;
}

.filter-card {
  margin-bottom: 24px;
  border-radius: 8px;
}

.results-area {
  min-height: 200px;
}

.product-card {
  cursor: pointer;
  margin-bottom: 20px;
  border-radius: 8px;
  overflow: hidden;
  transition: transform 0.2s;
}

.product-card:hover {
  transform: translateY(-4px);
}

.card-cover {
  width: 100%;
  height: 210px;
  object-fit: cover;
}

.card-body {
  padding: 14px 16px;
}

.card-body h4 {
  margin: 0 0 8px;
  font-size: 15px;
  font-weight: 600;
  color: #333;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.price {
  color: #f56c6c;
  font-size: 22px;
  font-weight: 700;
  margin: 0 0 8px;
}

.price .symbol {
  font-size: 14px;
}

</style>
