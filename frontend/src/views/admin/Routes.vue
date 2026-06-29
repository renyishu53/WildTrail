<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { getAdminRoutes, updateRouteStatus } from '../../api/modules/admin'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Search } from '@element-plus/icons-vue'

const router = useRouter()

const loading = ref<boolean>(false)
const list = ref<Array<Record<string, any>>>([])
const total = ref<number>(0)
const page = ref<number>(1)
const pageSize = ref<number>(20)
const searchKeyword = ref<string>('')
const statusFilter = ref<string>('')

const statusOptions = [
  { value: '', label: '全部' },
  { value: 'published', label: '已发布' },
  { value: 'pending', label: '待审核' },
  { value: 'offline', label: '已下线' },
  { value: 'rejected', label: '已驳回' },
]

const statusLabelMap: Record<string, string> = {
  published: '已发布',
  pending: '待审核',
  rejected: '已驳回',
  offline: '已下线',
}

const statusTypeMap: Record<string, string> = {
  published: 'success',
  pending: 'warning',
  rejected: 'danger',
  offline: 'info',
}

const categoryMap: Record<string, string> = {
  day_hike: '一日徒步',
  short: '短线',
  heavy: '重装',
  camping: '露营',
}

const difficultyMap: Record<string, string> = {
  easy: '简单',
  medium: '中等',
  hard: '困难',
}

async function fetchData() {
  loading.value = true
  try {
    const params: Record<string, unknown> = {
      page: page.value,
      page_size: pageSize.value,
      keyword: searchKeyword.value || undefined,
      status: statusFilter.value || undefined,
    }
    const res = await getAdminRoutes(params)
    list.value = (res.data?.data?.list || []) as Array<Record<string, any>>
    total.value = (res.data?.data?.total || 0) as number
  } catch (e: any) {
    ElMessage.error(e.response?.data?.msg || e.message || '加载路线列表失败')
    list.value = []
  } finally {
    loading.value = false
  }
}

function handleSearch() {
  page.value = 1
  fetchData()
}

function handleFilterChange() {
  page.value = 1
  fetchData()
}

function handlePageChange(val: number) {
  page.value = val
  fetchData()
}

async function handleStatusChange(row: Record<string, any>, newStatus: string) {
  const label = statusLabelMap[newStatus] || newStatus
  try {
    await ElMessageBox.confirm(`确定将路线状态改为「${label}」吗？`, '确认操作', {
      confirmButtonText: '确定',
      cancelButtonText: '取消',
      type: 'warning',
    })
    await updateRouteStatus(row.id, newStatus)
    ElMessage.success('状态更新成功')
    fetchData()
  } catch (e: any) {
    if (e !== 'cancel') ElMessage.error(e.response?.data?.msg || e.message || '操作失败')
  }
}

function handleEdit(row: Record<string, any>) {
  router.push(`/routes/${row.id}/edit`)
}

onMounted(() => fetchData())
</script>

<template>
  <div class="admin-routes">
    <h1 class="page-title">路线管理</h1>

    <el-card shadow="never">
      <!-- Filter & Search -->
      <div class="filter-row">
        <el-select v-model="statusFilter" placeholder="状态筛选" clearable style="width: 140px" @change="handleFilterChange">
          <el-option v-for="opt in statusOptions" :key="opt.value" :label="opt.label" :value="opt.value" />
        </el-select>
        <el-input
          v-model="searchKeyword"
          placeholder="搜索路线名称..."
          style="width: 240px; margin-left: 12px"
          clearable
          @keydown.enter="handleSearch"
          @clear="handleSearch"
        >
          <template #append>
            <el-button @click="handleSearch">
              <el-icon><Search /></el-icon>
            </el-button>
          </template>
        </el-input>
      </div>

      <el-table :data="list" v-loading="loading" style="width: 100%">
        <el-table-column label="ID" prop="id" width="70" />
        <el-table-column label="路线名称" prop="title" min-width="160" show-overflow-tooltip />
        <el-table-column label="分类" width="100">
          <template #default="{ row }">
            <el-tag size="small" effect="plain">{{ categoryMap[row.category] || row.category }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="地区" prop="region" width="100" />
        <el-table-column label="难度" width="80">
          <template #default="{ row }">
            <el-tag size="small" type="info" effect="plain">{{ difficultyMap[row.difficulty] || row.difficulty }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="距离" width="80">
          <template #default="{ row }">{{ row.distance || 0 }} km</template>
        </el-table-column>
        <el-table-column label="发布者" width="110">
          <template #default="{ row }">
            {{ row.publisher_name || row.publisher_id || '-' }}
          </template>
        </el-table-column>
        <el-table-column label="浏览量" width="80">
          <template #default="{ row }">{{ row.views || 0 }}</template>
        </el-table-column>
        <el-table-column label="点赞" width="60">
          <template #default="{ row }">{{ row.likes || 0 }}</template>
        </el-table-column>
        <el-table-column label="状态" width="90">
          <template #default="{ row }">
            <el-tag :type="statusTypeMap[row.status] || 'info'" size="small">
              {{ statusLabelMap[row.status] || row.status }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="创建时间" width="170">
          <template #default="{ row }">{{ row.created_at || '-' }}</template>
        </el-table-column>
        <el-table-column label="操作" width="200" fixed="right">
          <template #default="{ row }">
            <el-button
              size="small"
              type="primary"
              @click="handleEdit(row)"
            >
              编辑
            </el-button>
            <el-button
              v-if="row.status === 'published'"
              size="small"
              type="warning"
              @click="handleStatusChange(row, 'offline')"
            >
              下线
            </el-button>
            <el-button
              v-if="row.status === 'offline'"
              size="small"
              type="success"
              @click="handleStatusChange(row, 'published')"
            >
              上线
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
  </div>
</template>

<style scoped>
.admin-routes {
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