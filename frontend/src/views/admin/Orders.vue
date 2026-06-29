<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { getAdminOrders } from '../../api/modules/admin'
import { ElMessage } from 'element-plus'
import type { Order } from '../../types'

const loading = ref<boolean>(false)
const list = ref<Order[]>([])
const total = ref<number>(0)
const page = ref<number>(1)
const pageSize = ref<number>(10)
const statusFilter = ref<string>('')

const statusOptions = [
  { value: '', label: '全部' },
  { value: 'pending_pay', label: '待支付' },
  { value: 'paid', label: '已支付' },
  { value: 'cancelled', label: '已取消' },
  { value: 'timeout', label: '已超时' },
]

const statusMap: Record<string, { label: string; type: string }> = {
  pending_pay: { label: '待支付', type: 'warning' },
  paid: { label: '已支付', type: 'success' },
  cancelled: { label: '已取消', type: 'info' },
  timeout: { label: '已超时', type: 'danger' },
}

async function fetchData() {
  loading.value = true
  try {
    const params = {
      page: page.value,
      page_size: pageSize.value,
      status: statusFilter.value || undefined,
    }
    const res = await getAdminOrders(params)
    list.value = res.data?.data?.list || []
    total.value = res.data?.data?.total || 0
  } catch (e: any) {
    ElMessage.error(e.response?.data?.msg || e.message || '加载订单列表失败')
    list.value = []
  } finally {
    loading.value = false
  }
}

function handleFilterChange() {
  page.value = 1
  fetchData()
}

function handlePageChange(val: number) {
  page.value = val
  fetchData()
}

function getStatusLabel(status: string): string {
  return statusMap[status]?.label || status
}

function getStatusType(status: string): string {
  return statusMap[status]?.type || 'info'
}

onMounted(() => fetchData())
</script>

<template>
  <div class="admin-orders">
    <h1 class="page-title">订单管理</h1>

    <el-card shadow="never">
      <!-- Status Filter -->
      <div class="filter-row">
        <el-radio-group v-model="statusFilter" @change="handleFilterChange">
          <el-radio-button v-for="opt in statusOptions" :key="opt.value" :value="opt.value">
            {{ opt.label }}
          </el-radio-button>
        </el-radio-group>
      </div>

      <el-table :data="list" v-loading="loading" style="width: 100%">
        <el-table-column type="expand">
          <template #default="{ row }">
            <div class="expand-content">
              <h4>订单商品</h4>
              <div v-if="row.items && row.items.length">
                <div v-for="item in row.items" :key="item.id" class="expand-item">
                  <el-image
                    v-if="item.image"
                    :src="item.image"
                    fit="cover"
                    style="width: 60px; height: 60px; border-radius: 4px; margin-right: 10px"
                  />
                  <span>{{ item.name || item.product_name }}</span>
                  <span style="margin: 0 10px">x{{ item.quantity }}</span>
                  <span style="color: #f56c6c">￥{{ item.price }}</span>
                </div>
              </div>
              <div v-else>
                <p>{{ row.items_summary || '无商品详情' }}</p>
              </div>
            </div>
          </template>
        </el-table-column>
        <el-table-column label="订单号" width="200">
          <template #default="{ row }">
            {{ row.order_no || row.id }}
          </template>
        </el-table-column>
        <el-table-column label="用户ID" prop="user_id" width="80" />
        <el-table-column label="金额" width="120">
          <template #default="{ row }">
            <span class="order-amount">￥{{ row.total_amount || row.amount }}</span>
          </template>
        </el-table-column>
        <el-table-column label="状态" width="90">
          <template #default="{ row }">
            <el-tag :type="getStatusType(row.status)" size="small">
              {{ getStatusLabel(row.status) }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="时间" width="170">
          <template #default="{ row }">
            {{ row.created_at || row.create_time }}
          </template>
        </el-table-column>
      </el-table>

      <div class="pagination-wrap" v-if="total > pageSize">
        <el-pagination
          v-model:current-page="page"
          :page-size="pageSize"
          :total="total"
          layout="prev, pager, next, total"
          @current-change="handlePageChange"
        />
      </div>
    </el-card>
  </div>
</template>

<style scoped>
.admin-orders {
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
}

.order-amount {
  color: #f56c6c;
  font-weight: 600;
}

.expand-content {
  padding: 10px 20px;
}

.expand-content h4 {
  margin: 0 0 10px;
  font-size: 14px;
  color: #666;
}

.expand-item {
  display: flex;
  align-items: center;
  margin-bottom: 8px;
  font-size: 14px;
}

.pagination-wrap {
  display: flex;
  justify-content: center;
  margin-top: 20px;
}
</style>
