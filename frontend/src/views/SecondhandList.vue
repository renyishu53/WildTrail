<script setup lang="ts">
import { reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { Plus, Search } from '@element-plus/icons-vue'
import AppPagination from '../components/AppPagination.vue'
import { getSecondhandList, createSecondhand } from '../api/modules/secondhand'
import { uploadImage } from '../api/modules/uploads'
import { useAuthStore } from '../stores/auth'
import { firstImage as getFirstImage, getProductCategoryLabel, getProductConditionLabel, uniqueById } from '../utils'

const router = useRouter()
const route = useRoute()
const authStore = useAuthStore()
const loading = ref(false)
const list = ref<Array<Record<string, any>>>([])
const total = ref(0)
const dialogVisible = ref(false)
const submitting = ref(false)
const imageUrls = ref<string[]>([])
const uploadingImage = ref(false)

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
  condition: queryString(route.query.condition),
})

const postForm = reactive({
  name: '',
  category: '',
  condition: 'good',
  price: '',
  description: '',
  images: '',
})

const categoryOptions = [
  { value: '', label: '全部' },
  { value: 'clothing', label: '速干服饰' },
  { value: 'protection', label: '登山护具' },
  { value: 'camping', label: '露营配件' },
  { value: 'food', label: '路餐零食' },
]

const conditionOptions = [
  { value: '', label: '全部' },
  { value: 'like_new', label: '几乎全新' },
  { value: 'good', label: '轻微使用' },
  { value: 'fair', label: '正常磨损' },
  { value: 'worn', label: '明显磨损' },
]

async function fetchData() {
  loading.value = true
  try {
    const res = await getSecondhandList({
      page: page.value,
      page_size: pageSize.value,
      keyword: searchForm.keyword || undefined,
      category: searchForm.category || undefined,
      condition: searchForm.condition || undefined,
    })
    list.value = uniqueById(res.data?.data?.list || []) as Array<Record<string, any>>
    total.value = res.data?.data?.total || 0
  } catch (e: any) {
    list.value = []
    ElMessage.error(e.response?.data?.msg || e.message || '加载二手装备失败')
  } finally {
    loading.value = false
  }
}

watch(
  () => [route.query.keyword, route.query.category, route.query.condition, route.query.page, route.query.page_size],
  ([keyword, category, condition, nextPage, nextPageSize]) => {
    searchForm.keyword = queryString(keyword)
    searchForm.category = queryString(category)
    searchForm.condition = queryString(condition)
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
      category: searchForm.category || undefined,
      condition: searchForm.condition || undefined,
      page: 1,
      page_size: pageSize.value,
    },
  })
}

function handleReset() {
  Object.assign(searchForm, { keyword: '', category: '', condition: '' })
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
  Object.assign(postForm, { name: '', category: '', condition: 'good', price: '', description: '', images: '' })
  imageUrls.value = []
  dialogVisible.value = true
}

async function handleUploadImage(options: { file: File; onSuccess?: (response: unknown) => void; onError?: (error: Error) => void }) {
  uploadingImage.value = true
  try {
    const res = await uploadImage(options.file, 'secondhand')
    const url = res.data?.data?.url
    if (url) {
      imageUrls.value = [...imageUrls.value, url].slice(0, 3)
      postForm.images = imageUrls.value.join(',')
      options.onSuccess?.(res.data)
      ElMessage.success('图片上传成功')
    }
  } catch (error) {
    options.onError?.(error as Error)
    ElMessage.error('图片上传失败')
  } finally {
    uploadingImage.value = false
  }
}

function handleRemoveImage(file: Record<string, any>) {
  const url = file.response?.data?.url || file.url
  imageUrls.value = imageUrls.value.filter((item) => item !== url)
  postForm.images = imageUrls.value.join(',')
}

async function handlePost() {
  if (!postForm.name || !postForm.price) {
    ElMessage.warning('请填写名称和价格')
    return
  }
  submitting.value = true
  try {
    const res = await createSecondhand({
      name: postForm.name,
      category: postForm.category,
      condition: postForm.condition,
      price: Number(postForm.price),
      description: postForm.description,
      images: postForm.images ? postForm.images.split(',').map((item) => item.trim()).filter(Boolean) : [],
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

function getConditionType(cond: string) {
  const map: Record<string, string> = { new: 'success', like_new: 'success', good: 'warning', fair: 'info', worn: 'danger' }
  return map[cond] || 'info'
}

function itemImage(item: Record<string, any>): string {
  return getFirstImage(item.images || item.image || item.cover)
}

function goToDetail(id: number | string) {
  router.push(`/secondhand/${id}`)
}
</script>

<template>
  <div class="secondhand-page">
    <div class="page-header">
      <h1 class="page-title">二手装备</h1>
      <el-button type="primary" @click="openPostDialog">
        <el-icon><Plus /></el-icon> 发布二手
      </el-button>
    </div>

    <el-card class="filter-card" shadow="never">
      <el-form :model="searchForm" inline @keydown.enter="handleSearch">
        <el-form-item label="关键词">
          <el-input v-model="searchForm.keyword" placeholder="搜索装备..." clearable />
        </el-form-item>
        <el-form-item label="分类">
          <el-select v-model="searchForm.category" placeholder="全部" clearable>
            <el-option v-for="opt in categoryOptions" :key="opt.value" :label="opt.label" :value="opt.value" />
          </el-select>
        </el-form-item>
        <el-form-item label="成色">
          <el-select v-model="searchForm.condition" placeholder="全部" clearable>
            <el-option v-for="opt in conditionOptions" :key="opt.value" :label="opt.label" :value="opt.value" />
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
          <el-card class="item-card" :class="{ sold: item.status === 'sold' }" shadow="hover" :body-style="{ padding: '0' }" @click="goToDetail(item.id)">
            <div class="card-cover-wrap">
              <el-image :src="itemImage(item)" fit="cover" class="card-cover" />
              <div v-if="item.status === 'sold'" class="sold-overlay">已卖出</div>
            </div>
            <div class="card-body">
              <h4>{{ item.name }}</h4>
              <p class="price">￥{{ item.price }}</p>
              <div class="card-tags">
                <el-tag v-if="item.category" size="small" effect="plain">{{ getProductCategoryLabel(item.category) }}</el-tag>
                <el-tag v-if="item.condition" size="small" :type="getConditionType(item.condition)" effect="plain">
                  {{ getProductConditionLabel(item.condition) }}
                </el-tag>
                <el-tag v-if="item.status === 'sold'" size="small" type="danger" effect="dark">已卖出</el-tag>
              </div>
            </div>
          </el-card>
        </el-col>
      </el-row>

      <el-empty v-if="!loading && list.length === 0" description="暂无二手装备" />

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

    <el-dialog v-model="dialogVisible" title="发布二手装备" width="500px" destroy-on-close>
      <el-form :model="postForm" label-position="top">
        <el-form-item label="名称" required>
          <el-input v-model="postForm.name" placeholder="装备名称" />
        </el-form-item>
        <el-form-item label="分类">
          <el-select v-model="postForm.category" placeholder="请选择" style="width: 100%">
            <el-option v-for="opt in categoryOptions.slice(1)" :key="opt.value" :label="opt.label" :value="opt.value" />
          </el-select>
        </el-form-item>
        <el-form-item label="成色">
          <el-select v-model="postForm.condition" placeholder="请选择" style="width: 100%">
            <el-option v-for="opt in conditionOptions.slice(1)" :key="opt.value" :label="opt.label" :value="opt.value" />
          </el-select>
        </el-form-item>
        <el-form-item label="价格" required>
          <el-input v-model="postForm.price" placeholder="价格" type="number" />
        </el-form-item>
        <el-form-item label="图片">
          <el-upload
            list-type="picture-card"
            :limit="3"
            :http-request="handleUploadImage"
            :on-remove="handleRemoveImage"
            :disabled="uploadingImage"
            accept=".jpg,.jpeg,.png,.webp"
          >
            <el-icon><Plus /></el-icon>
          </el-upload>
        </el-form-item>
        <el-form-item label="图片路径">
          <el-input v-model="postForm.images" placeholder="多个图片用英文逗号分隔，例如 /static/products/a.jpg" />
        </el-form-item>
        <el-form-item label="描述">
          <el-input v-model="postForm.description" type="textarea" :rows="4" placeholder="描述装备情况、购买时间、磨损位置等" />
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
.secondhand-page {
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

.item-card {
  margin-bottom: 20px;
  border-radius: 8px;
  overflow: hidden;
  cursor: pointer;
  transition: transform 0.2s;
}

.item-card.sold {
  opacity: 0.7;
}

.item-card.sold:hover {
  opacity: 0.85;
}

.item-card:hover {
  transform: translateY(-4px);
}

.card-cover-wrap {
  position: relative;
}

.card-cover {
  width: 100%;
  height: 220px;
  object-fit: cover;
}

.sold-overlay {
  position: absolute;
  top: 0;
  left: 0;
  width: 100%;
  height: 100%;
  background: rgba(0, 0, 0, 0.5);
  display: flex;
  align-items: center;
  justify-content: center;
  color: #fff;
  font-size: 24px;
  font-weight: 800;
  letter-spacing: 4px;
}

.card-body {
  padding: 16px;
}

.card-body h4 {
  margin: 0 0 8px;
  font-size: 17px;
  font-weight: 700;
  color: #333;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.price {
  color: #f56c6c;
  font-size: 24px;
  font-weight: 800;
  margin: 0 0 10px;
}

.card-tags {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
}

</style>
