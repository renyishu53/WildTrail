<template>
  <div class="admin-notifications-page">
    <el-card class="page-card">
      <template #header>
        <div class="card-header">
          <span class="card-title">系统通知</span>
          <div class="header-actions">
            <el-button 
              :icon="Refresh" 
              @click="fetchNotifications()" 
              :loading="loading"
            >
              刷新
            </el-button>
            <el-button 
              type="primary" 
              :disabled="!selectedRows.length"
              @click="markSelectedAsRead"
            >
              标记已读
            </el-button>
          </div>
        </div>
      </template>

      <!-- 过滤器 -->
      <div class="filter-section">
        <el-form :model="filters" inline>
          <el-form-item label="通知类型">
            <el-select v-model="filters.type" placeholder="请选择类型" clearable>
              <el-option value="" label="全部" />
              <el-option value="admin_order_status" label="订单状态" />
              <el-option value="admin_post_review" label="内容审核" />
              <el-option value="admin_secondhand_review" label="二手审核" />
            </el-select>
          </el-form-item>
          <el-form-item label="状态">
            <el-select v-model="filters.readStatus" placeholder="请选择状态" clearable>
              <el-option value="" label="全部" />
              <el-option value="read" label="已读" />
              <el-option value="unread" label="未读" />
            </el-select>
          </el-form-item>
          <el-form-item>
            <el-button type="primary" @click="fetchNotifications()">搜索</el-button>
            <el-button @click="resetFilters()">重置</el-button>
          </el-form-item>
        </el-form>
      </div>

      <!-- 表格 -->
      <el-table
        v-loading="loading"
        :data="tableData"
        @selection-change="handleSelectionChange"
        stripe
      >
        <el-table-column type="selection" width="55" />
        <el-table-column prop="title" label="标题" min-width="200">
          <template #default="{ row }">
            <span :class="row.is_read ? 'read' : 'unread'">{{ row.title }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="content" label="内容" min-width="300" show-overflow-tooltip />
        <el-table-column prop="type" label="类型" width="120">
          <template #default="{ row }">
            <el-tag :type="getTypeTagType(row.type)">
              {{ getTypeLabel(row.type) }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="created_at" label="时间" width="160">
          <template #default="{ row }">
            {{ formatTime(row.created_at) }}
          </template>
        </el-table-column>
        <el-table-column label="状态" width="100">
          <template #default="{ row }">
            <el-tag :type="row.is_read ? 'info' : 'warning'" size="small">
              {{ row.is_read ? '已读' : '未读' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="150" fixed="right">
          <template #default="{ row }">
            <el-button 
              type="primary" 
              size="small" 
              :disabled="row.is_read"
              @click="markAsRead(row)"
            >
              标记已读
            </el-button>
            <el-button 
              type="text" 
              size="small"
              @click="viewDetails(row)"
            >
              查看
            </el-button>
          </template>
        </el-table-column>
      </el-table>

      <!-- 分页 -->
      <div class="pagination-wrapper">
        <el-pagination
          v-model:current-page="pagination.page"
          v-model:page-size="pagination.pageSize"
          :total="pagination.total"
          :page-sizes="[10, 20, 50, 100]"
          layout="total, sizes, prev, pager, next, jumper"
          @size-change="handleSizeChange"
          @current-change="handleCurrentChange"
        />
      </div>
    </el-card>

    <!-- 详情对话框 -->
    <el-dialog v-model="detailDialog.visible" title="通知详情" width="600px">
      <div class="notification-detail">
        <h3>{{ detailDialog.data.title }}</h3>
        <p class="detail-content">{{ detailDialog.data.content }}</p>
        <div class="detail-meta">
          <p><strong>类型:</strong> {{ getTypeLabel(detailDialog.data.type) }}</p>
          <p><strong>时间:</strong> {{ formatTime(detailDialog.data.created_at) }}</p>
          <p><strong>状态:</strong> 
            <el-tag :type="detailDialog.data.is_read ? 'info' : 'warning'" size="small">
              {{ detailDialog.data.is_read ? '已读' : '未读' }}
            </el-tag>
          </p>
        </div>
      </div>
      <template #footer>
        <el-button @click="detailDialog.visible = false">关闭</el-button>
        <el-button 
          type="primary" 
          :disabled="detailDialog.data.is_read"
          @click="markAsRead(detailDialog.data)"
        >
          标记已读
        </el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Refresh } from '@element-plus/icons-vue'
import { getNotifications, markRead, markAllRead } from '@/api/modules/notifications'
import type { Notification as AppNotification } from '@/types'

// 响应式数据
const loading = ref<boolean>(false)
const selectedRows = ref<AppNotification[]>([])

// 表格数据
const tableData = ref<AppNotification[]>([])
const pagination = reactive({
  page: 1,
  pageSize: 20,
  total: 0
})

// 过滤器
const filters = reactive({
  type: '',
  readStatus: ''
})

// 详情对话框
const detailDialog = reactive({
  visible: false,
  data: null as AppNotification | null,
})

// 获取通知列表
async function fetchNotifications() {
  loading.value = true
  try {
    const params = {
      page: pagination.page,
      page_size: pagination.pageSize,
      type: filters.type || undefined,
    }
    const res = await getNotifications(params)
    const data = res.data?.data
    if (data) {
      tableData.value = data.list || []
      pagination.total = data.total || 0
    } else {
      tableData.value = []
      pagination.total = 0
    }
  } catch (error) {
    ElMessage.error('获取通知列表失败')
    tableData.value = []
    pagination.total = 0
  } finally {
    loading.value = false
  }
}

// 事件处理
function handleSelectionChange(rows: AppNotification[]) {
  selectedRows.value = rows
}

function handleSizeChange(size: number) {
  pagination.pageSize = size
  fetchNotifications()
}

function handleCurrentChange(page: number) {
  pagination.page = page
  fetchNotifications()
}

function resetFilters() {
  filters.type = ''
  filters.readStatus = ''
  pagination.page = 1
  fetchNotifications()
}

// 通知类型标签
function getTypeTagType(type: string): string {
  switch (type) {
    case 'admin_order_status':
      return 'primary'
    case 'admin_post_review':
      return 'success'
    case 'admin_secondhand_review':
      return 'warning'
    default:
      return 'info'
  }
}

// 通知类型标签文本
function getTypeLabel(type: string): string {
  const map: Record<string, string> = {
    'admin_order_status': '订单状态',
    'admin_post_review': '内容审核',
    'admin_secondhand_review': '二手审核',
    'order_status': '订单状态',
    'order_payment': '订单支付',
    'post_review': '内容审核',
    'post_like': '内容点赞',
    'post_favorite': '内容收藏',
    'post_comment': '内容评论',
    'secondhand_review': '二手审核',
  }
  return map[type] || type
}

// 时间格式化
function formatTime(timeStr: string): string {
  if (!timeStr) return ''
  const date = new Date(timeStr)
  return date.toLocaleString('zh-CN')
}

// 标记已读
async function markAsRead(row: AppNotification) {
  try {
    await markRead(row.id)
    row.is_read = true
    ElMessage.success('已标记为已读')
  } catch (error) {
    ElMessage.error('标记已读失败')
  }
}

// 批量标记已读
async function markSelectedAsRead() {
  if (!selectedRows.value.length) {
    ElMessage.warning('请先选择要标记的记录')
    return
  }

  try {
    await ElMessageBox.confirm(
      `确定要标记 ${selectedRows.value.length} 条通知为已读吗？`,
      '确认操作',
      { type: 'warning' }
    )

    const promises = selectedRows.value.map(row => markRead(row.id))
    await Promise.all(promises)
    
    // 更新本地数据
    selectedRows.value.forEach(row => {
      row.is_read = true
    })
    
    ElMessage.success('批量标记已读成功')
    fetchNotifications() // 重新获取数据
  } catch (error) {
    if (error !== 'cancel') {
      ElMessage.error('批量标记已读失败')
    }
  }
}

// 查看详情
function viewDetails(row: AppNotification) {
  detailDialog.data = row
  detailDialog.visible = true
}

// 页面初始化
onMounted(() => {
  fetchNotifications()
})
</script>

<style scoped>
.admin-notifications-page {
  padding: 20px;
  background-color: #f5f7fa;
  min-height: 100vh;
}

.page-card {
  margin-bottom: 20px;
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.card-title {
  font-size: 18px;
  font-weight: bold;
}

.header-actions {
  display: flex;
  gap: 12px;
}

.filter-section {
  margin-bottom: 20px;
  padding: 16px;
  background-color: #fafafa;
  border-radius: 4px;
}

.read {
  color: #909399;
}

.unread {
  color: #303133;
  font-weight: 500;
}

.pagination-wrapper {
  margin-top: 20px;
  text-align: right;
}

.notification-detail h3 {
  margin: 0 0 15px 0;
  color: #303133;
}

.detail-content {
  margin: 15px 0;
  padding: 15px;
  background-color: #f5f7fa;
  border-radius: 4px;
  line-height: 1.6;
}

.detail-meta {
  margin-top: 20px;
  padding-top: 15px;
  border-top: 1px solid #ebeef5;
}

.detail-meta p {
  margin: 5px 0;
  line-height: 1.6;
}
</style>
