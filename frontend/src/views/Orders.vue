<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { getOrders, cancelOrder } from '../api/modules/orders'
import { payOrder } from '../api/modules/payment'
import { ElMessage } from 'element-plus'
import type { Order } from '../types'

const router = useRouter()

const loading = ref<boolean>(false)
const list = ref<Order[]>([])
const total = ref<number>(0)
const page = ref<number>(1)
const pageSize = ref<number>(10)
const statusFilter = ref<string>('')
const expandedRows = ref<Array<number | string>>([])

const statusOptions = [
  { value: '', label: '全部' },
  { value: 'pending_pay', label: '待支付' },
  { value: 'paid', label: '已支付' },
  { value: 'cancelled', label: '已取消' },
  { value: 'timeout', label: '超时' },
]

const statusMap = {
  pending_pay: { label: '待支付', type: 'warning' },
  paid: { label: '已支付', type: 'success' },
  cancelled: { label: '已取消', type: 'info' },
  timeout: { label: '已超时', type: 'danger' },
}

async function fetchData() {
  loading.value = true
  try {
    const res = await getOrders(statusFilter.value || undefined)
    const data = res.data?.data as { list?: Order[]; total?: number } | Order[]
    const arr = Array.isArray(data) ? data : (data?.list || [])
    list.value = arr
    total.value = Array.isArray(data) ? data.length : (data?.total || 0)
  } catch (e: any) {
    ElMessage.error(e.response?.data?.msg || e.message || '加载订单失败')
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

async function handlePay(row: Order & { order_id?: number | string }) {
  try {
    const orderId = row.id || row.order_id
    const res = await payOrder(orderId)
    const payUrl = res.data?.data?.pay_url as string | undefined
    if (payUrl) {
      // 直接跳转到支付宝支付页面
      sessionStorage.setItem('pending_payment_order_id', String(orderId))
      window.location.href = payUrl
    } else {
      ElMessage.error('获取支付链接失败')
    }
  } catch (e: unknown) {
    const err = e as { response?: { data?: { msg?: string } }; message?: string }
    ElMessage.error(err.response?.data?.msg || err.message || '支付失败')
  }
}

async function handleCancel(row: Order & { order_id?: number | string }) {
  const orderId = row.id || row.order_id
  try {
    await cancelOrder(orderId as number)
    ElMessage.success('订单已取消')
    fetchData()
  } catch (e: unknown) {
    const err = e as { response?: { data?: { msg?: string } }; message?: string }
    ElMessage.error(err.response?.data?.msg || err.message || '取消订单失败')
  }
}

function handleRowClick(row: Order & { order_id?: number | string }) {
  // Toggle expand
  const idx = expandedRows.value.indexOf(row.id || row.order_id)
  if (idx > -1) {
    expandedRows.value.splice(idx, 1)
  } else {
    expandedRows.value.push(row.id || row.order_id)
  }
}

function goToCart() {
  router.push('/cart')
}

function getStatusLabel(status: string): string {
  return (statusMap as Record<string, { label: string }>)[status]?.label || status
}

function getStatusType(status: string): string {
  return (statusMap as Record<string, { type: string }>)[status]?.type || 'info'
}

onMounted(() => fetchData())
</script>

<template>
  <div class="orders-page">
    <div class="page-header">
      <h1 class="page-title">我的订单</h1>
    </div>

    <!-- Status Filter -->
    <div class="filter-row">
      <el-radio-group v-model="statusFilter" @change="handleFilterChange">
        <el-radio-button
          v-for="opt in statusOptions"
          :key="opt.value"
          :value="opt.value"
        >
          {{ opt.label }}
        </el-radio-button>
      </el-radio-group>
    </div>

    <!-- Order Table -->
    <el-card shadow="never" v-loading="loading">
      <el-table
        :data="list"
        style="width: 100%"
        @row-click="handleRowClick"
        :row-class-name="() => 'order-row'"
      >
        <el-table-column label="订单号" width="200">
          <template #default="{ row }">
            {{ row.order_no || row.id }}
          </template>
        </el-table-column>
        <el-table-column label="摘要" min-width="200">
          <template #default="{ row }">
            {{ row.items_summary || `${row.items_count || 0} 件商品` }}
          </template>
        </el-table-column>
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
        <el-table-column label="操作" width="160">
          <template #default="{ row }">
            <template v-if="row.status === 'pending_pay'">
              <el-button type="primary" size="small" @click.stop="handlePay(row)">
                去支付
              </el-button>
              <el-button type="danger" size="small" plain @click.stop="handleCancel(row)">
                取消
              </el-button>
            </template>
          </template>
        </el-table-column>
      </el-table>

      <el-empty v-if="!loading && list.length === 0" description="暂无订单" />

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
.orders-page {
  padding-bottom: 40px;
}

.page-header {
  margin-bottom: 20px;
}

.page-title {
  font-size: 26px;
  font-weight: 700;
  margin: 0;
  color: #333;
}

.filter-row {
  margin-bottom: 20px;
}

.order-row {
  cursor: pointer;
}

.order-amount {
  color: #f56c6c;
  font-weight: 600;
}

.pagination-wrap {
  display: flex;
  justify-content: center;
  margin-top: 20px;
}
</style>
