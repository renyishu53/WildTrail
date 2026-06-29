<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { getAdminProducts, toggleProductStatus, updateProduct } from '../../api/modules/admin'
import { uploadImage } from '../../api/modules/uploads'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Edit, Plus } from '@element-plus/icons-vue'
import { normalizeImages } from '../../utils'

const loading = ref<boolean>(false)
const list = ref<Array<Record<string, unknown>>>([])
const total = ref<number>(0)
const page = ref<number>(1)
const pageSize = ref<number>(20)
const statusFilter = ref<string>('')
const searchKeyword = ref<string>('')
const activeTab = ref<string>('all') // all | new | secondhand

// 编辑弹窗
const editDialogVisible = ref(false)
const editingProduct = ref<Record<string, unknown>>({})
const editImageUrls = ref<string[]>([])
const uploadingImage = ref(false)
const editForm = ref({
  name: '',
  category: '',
  price: 0,
  stock: 0,
  description: '',
})

const statusOptions = [
  { value: '', label: '全部' },
  { value: 'on', label: '已上架' },
  { value: 'off', label: '已下架' },
  { value: 'pending', label: '待审核' },
  { value: 'rejected', label: '已驳回' },
  { value: 'sold', label: '已售出' },
]

const categoryOptions = [
  { value: 'clothing', label: '服装' },
  { value: 'protection', label: '防护' },
  { value: 'camping', label: '露营' },
  { value: 'food', label: '食品' },
]

const categoryMap: Record<string, string> = {
  clothing: '服装',
  protection: '防护',
  camping: '露营',
  food: '食品',
}

const statusLabelMap: Record<string, string> = {
  on: '已上架',
  off: '已下架',
  pending: '待审核',
  rejected: '已驳回',
  sold: '已售出',
}

const statusTypeMap: Record<string, string> = {
  on: 'success',
  off: 'info',
  pending: 'warning',
  rejected: 'danger',
  sold: '',
}

async function fetchData() {
  loading.value = true
  try {
    const params: Record<string, unknown> = {
      page: page.value,
      page_size: pageSize.value,
      status: statusFilter.value || undefined,
      keyword: searchKeyword.value || undefined,
    }
    // Tab 筛选：all=全部, new=全新装备, secondhand=二手
    if (activeTab.value === 'new') {
      params.is_secondhand = 'false'
    } else if (activeTab.value === 'secondhand') {
      params.is_secondhand = 'true'
    }
    const res = await getAdminProducts(params)
    list.value = res.data?.data?.list || []
    total.value = res.data?.data?.total || 0
  } catch (e) {
    ElMessage.error(e.response?.data?.msg || e.message || '加载商品列表失败')
    list.value = []
  } finally {
    loading.value = false
  }
}

function handleTabChange() {
  page.value = 1
  fetchData()
}

function handleFilterChange() {
  page.value = 1
  fetchData()
}

function handleSearch() {
  page.value = 1
  fetchData()
}

function handlePageChange(val: number) {
  page.value = val
  fetchData()
}

async function handleToggleStatus(row: Record<string, unknown>) {
  const currentStatus = row.status as string
  const newStatus = currentStatus === 'on' ? 'off' : 'on'
  const actionText = newStatus === 'on' ? '上架' : '下架'
  try {
    await ElMessageBox.confirm(`确定要${actionText}该商品吗？`, '确认操作', {
      confirmButtonText: '确定',
      cancelButtonText: '取消',
      type: 'warning',
    })
    await toggleProductStatus(row.id as number | string, newStatus)
    ElMessage.success(`${actionText}成功`)
    fetchData()
  } catch (e) {
    if (e !== 'cancel') ElMessage.error(e.response?.data?.msg || e.message || '操作失败')
  }
}

function imageUploadList() {
  return editImageUrls.value.map((url) => ({ name: url.split('/').pop() || url, url }))
}

function openEditDialog(row: Record<string, unknown>) {
  editingProduct.value = row
  editImageUrls.value = normalizeImages(row.images || row.image, '').filter(Boolean).slice(0, 3)
  editForm.value = {
    name: row.name as string || '',
    category: row.category as string || '',
    price: Number(row.price) || 0,
    stock: Number(row.stock) || 0,
    description: row.description as string || '',
  }
  editDialogVisible.value = true
}

async function handleUploadImage(options: { file: File; onSuccess?: (response: unknown) => void; onError?: (error: Error) => void }) {
  uploadingImage.value = true
  try {
    const scene = editingProduct.value.is_secondhand ? 'secondhand' : 'products'
    const res = await uploadImage(options.file, scene)
    const url = res.data?.data?.url
    if (url) {
      editImageUrls.value = [...editImageUrls.value, url].slice(0, 3)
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
  editImageUrls.value = editImageUrls.value.filter((item) => item !== url)
}

async function handleSaveEdit() {
  try {
    await updateProduct(editingProduct.value.id as number, {
      name: editForm.value.name,
      category: editForm.value.category,
      price: editForm.value.price,
      stock: editForm.value.stock,
      description: editForm.value.description,
      images: editImageUrls.value,
    })
    ElMessage.success('商品信息更新成功')
    editDialogVisible.value = false
    fetchData()
  } catch (e) {
    ElMessage.error(e.response?.data?.msg || e.message || '更新失败')
  }
}

onMounted(() => fetchData())
</script>

<template>
  <div class="admin-products">
    <h1 class="page-title">商品管理</h1>

    <el-card shadow="never">
      <!-- Tabs: 全部 / 装备 / 二手 -->
      <el-tabs v-model="activeTab" @tab-change="handleTabChange" style="margin-bottom: 8px">
        <el-tab-pane label="全部商品" name="all" />
        <el-tab-pane label="装备" name="new" />
        <el-tab-pane label="二手" name="secondhand" />
      </el-tabs>

      <!-- Filter & Search -->
      <div class="filter-row">
        <el-radio-group v-model="statusFilter" @change="handleFilterChange">
          <el-radio-button v-for="opt in statusOptions" :key="opt.value" :value="opt.value">
            {{ opt.label }}
          </el-radio-button>
        </el-radio-group>
        <el-input
          v-model="searchKeyword"
          placeholder="搜索商品名称..."
          style="width: 240px; margin-left: 16px"
          clearable
          @keydown.enter="handleSearch"
          @clear="handleSearch"
        />
        <el-button type="primary" style="margin-left: 8px" @click="handleSearch">搜索</el-button>
      </div>

      <el-table :data="list" v-loading="loading" style="width: 100%">
        <el-table-column :label="activeTab === 'secondhand' ? '用户ID' : 'ID'" width="80">
          <template #default="{ row }">
            {{ activeTab === 'secondhand' ? (row.seller_id ?? '-') : row.id }}
          </template>
        </el-table-column>
        <el-table-column label="名称" prop="name" min-width="160" show-overflow-tooltip />
        <el-table-column label="分类" width="90">
          <template #default="{ row }">
            <el-tag size="small" effect="plain">{{ categoryMap[row.category as string] || row.category || '-' }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="价格" width="100">
          <template #default="{ row }">
            <span style="color: #f56c6c; font-weight: 600">￥{{ row.price }}</span>
          </template>
        </el-table-column>
        <el-table-column label="库存" prop="stock" width="80" />
        <el-table-column label="类型" width="80">
          <template #default="{ row }">
            <el-tag size="small" :type="row.is_secondhand ? 'warning' : 'success'" effect="plain">
              {{ row.is_secondhand ? '二手' : '全新' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="状态" width="90">
          <template #default="{ row }">
            <el-tag :type="statusTypeMap[row.status as string] || 'info'" size="small">
              {{ statusLabelMap[row.status as string] || row.status || '-' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="创建时间" width="170">
          <template #default="{ row }">
            {{ row.created_at || '-' }}
          </template>
        </el-table-column>
        <el-table-column label="操作" width="160" fixed="right">
          <template #default="{ row }">
            <el-button
              type="primary"
              size="small"
              :icon="Edit"
              @click="openEditDialog(row)"
            >
              编辑
            </el-button>
            <el-button
              :type="row.status === 'on' ? 'danger' : 'success'"
              size="small"
              @click="handleToggleStatus(row)"
            >
              {{ row.status === 'on' ? '下架' : '上架' }}
            </el-button>
          </template>
        </el-table-column>
      </el-table>

      <div class="pagination-wrap" v-if="total > pageSize">
        <el-pagination
          v-model:current-page="page"
          :page-size="pageSize"
          :total="total"
          layout="prev, pager, next, jumper, total"
          @current-change="handlePageChange"
        />
      </div>
    </el-card>

    <!-- 编辑弹窗 -->
    <el-dialog
      v-model="editDialogVisible"
      title="编辑商品信息"
      width="500px"
      :close-on-click-modal="false"
    >
      <el-form :model="editForm" label-width="80px">
        <el-form-item label="图片">
          <el-upload
            list-type="picture-card"
            :limit="3"
            :file-list="imageUploadList()"
            :http-request="handleUploadImage"
            :on-remove="handleRemoveImage"
            :disabled="uploadingImage"
            accept=".jpg,.jpeg,.png,.webp"
          >
            <el-icon><Plus /></el-icon>
          </el-upload>
        </el-form-item>
        <el-form-item label="商品名称">
          <el-input v-model="editForm.name" placeholder="请输入商品名称" />
        </el-form-item>
        <el-form-item label="分类">
          <el-select v-model="editForm.category" placeholder="请选择分类" style="width: 100%">
            <el-option
              v-for="opt in categoryOptions"
              :key="opt.value"
              :label="opt.label"
              :value="opt.value"
            />
          </el-select>
        </el-form-item>
        <el-form-item label="价格">
          <el-input-number v-model="editForm.price" :min="0" :precision="2" style="width: 100%" />
        </el-form-item>
        <el-form-item label="库存">
          <el-input-number v-model="editForm.stock" :min="0" style="width: 100%" />
        </el-form-item>
        <el-form-item label="描述">
          <el-input
            v-model="editForm.description"
            type="textarea"
            :rows="3"
            placeholder="请输入商品描述"
          />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="editDialogVisible = false">取消</el-button>
        <el-button type="primary" @click="handleSaveEdit">保存</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<style scoped>
.admin-products {
  padding-bottom: 40px;
}

.page-title {
  font-size: 26px;
  font-weight: 700;
  margin: 0 0 24px;
  color: #333;
}

.filter-row {
  margin-bottom: 16px;
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
}

.pagination-wrap {
  display: flex;
  justify-content: center;
  margin-top: 20px;
}
</style>
