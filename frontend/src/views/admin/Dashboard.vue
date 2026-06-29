<script setup lang="ts">
import { ref, onMounted, onUnmounted, nextTick } from 'vue'
import { useRouter } from 'vue-router'
import { getDashboard, esSync, esRebuild } from '../../api/modules/admin'
import { ElMessage } from 'element-plus'
import * as echarts from 'echarts'
import { Refresh, RefreshRight, ShoppingBag, User, List, DocumentChecked, ArrowRight } from '@element-plus/icons-vue'
import type { DashboardData } from '../../types'

const router = useRouter()

interface DashboardStats {
  users: number
  routes: number
  products: number
  secondhand: number
  buddies: number
  qa: number
  orders: number
}

interface PendingStats {
  routes: number
  secondhand: number
  qa: number
}

const stats = ref<DashboardStats | null>(null)
const pending = ref<PendingStats | null>(null)
const loading = ref<boolean>(false)
const syncing = ref<boolean>(false)
const rebuilding = ref<boolean>(false)

// Chart refs
const pieChartRef = ref<HTMLElement | null>(null)
const barChartRef = ref<HTMLElement | null>(null)
let pieChart: echarts.ECharts | null = null
let barChart: echarts.ECharts | null = null

async function fetchDashboard() {
  loading.value = true
  try {
    const res = await getDashboard()
    const data = (res.data?.data || {}) as DashboardData
    stats.value = {
      users: data.users || 0,
      routes: data.routes_published || 0,
      products: data.products_listed || 0,
      secondhand: data.secondhand_listed || 0,
      buddies: data.buddy_recruiting || 0,
      qa: data.qa_published || 0,
      orders: data.orders_paid || 0,
    }
    pending.value = {
      routes: data.pending_routes || 0,
      secondhand: data.pending_secondhand || 0,
      qa: data.pending_qa || 0,
    }
    await nextTick()
    initCharts()
  } catch (e: any) {
    ElMessage.error(e.response?.data?.msg || e.message || '加载数据失败')
  } finally {
    loading.value = false
  }
}

async function handleEsSync() {
  syncing.value = true
  try {
    await esSync()
    ElMessage.success('ES 同步完成')
  } catch (e: any) {
    ElMessage.error(e.response?.data?.msg || e.message || 'ES 同步失败')
  } finally {
    syncing.value = false
  }
}

async function handleEsRebuild() {
  rebuilding.value = true
  try {
    await esRebuild()
    ElMessage.success('ES 重建完成')
  } catch (e: any) {
    ElMessage.error(e.response?.data?.msg || e.message || 'ES 重建失败')
  } finally {
    rebuilding.value = false
  }
}

function initCharts() {
  initPieChart()
  initBarChart()
}

function initPieChart() {
  if (!pieChartRef.value) return
  if (pieChart) pieChart.dispose()
  pieChart = echarts.init(pieChartRef.value)

  const data = stats.value
    ? [
        { value: stats.value.routes, name: '路线', itemStyle: { color: '#1a7a44' } },
        { value: stats.value.products, name: '装备', itemStyle: { color: '#e67e22' } },
        { value: stats.value.secondhand, name: '二手', itemStyle: { color: '#8d6e63' } },
        { value: stats.value.buddies, name: '搭子', itemStyle: { color: '#c0392b' } },
        { value: stats.value.qa, name: '问答', itemStyle: { color: '#219a52' } },
      ]
    : []

  const option = {
    tooltip: {
      trigger: 'item',
      backgroundColor: '#fff',
      borderColor: '#e8e0d5',
      textStyle: { color: '#3e3232', fontSize: 13 },
      formatter: '{b}: {c} ({d}%)',
    },
    legend: {
      orient: 'vertical',
      right: 10,
      top: 'center',
      textStyle: { color: '#78716c', fontSize: 12 },
      itemWidth: 10,
      itemHeight: 10,
      itemGap: 12,
    },
    series: [
      {
        type: 'pie',
        radius: ['55%', '78%'],
        center: ['38%', '50%'],
        avoidLabelOverlap: false,
        itemStyle: {
          borderRadius: 6,
          borderColor: '#fff',
          borderWidth: 3,
        },
        label: { show: false },
        emphasis: {
          label: { show: true, fontSize: 16, fontWeight: 'bold' },
          scaleSize: 8,
        },
        data,
      },
    ],
  }
  pieChart.setOption(option)
}

function initBarChart() {
  if (!barChartRef.value) return
  if (barChart) barChart.dispose()
  barChart = echarts.init(barChartRef.value)

  const pendingData = pending.value
    ? [
        { name: '路线', value: pending.value.routes, color: '#1a7a44' },
        { name: '二手', value: pending.value.secondhand, color: '#e67e22' },
        { name: '问答', value: pending.value.qa, color: '#219a52' },
      ]
    : []

  const option = {
    tooltip: {
      trigger: 'axis',
      backgroundColor: '#fff',
      borderColor: '#e8e0d5',
      textStyle: { color: '#3e3232', fontSize: 13 },
      axisPointer: { type: 'shadow' },
    },
    grid: {
      top: 10,
      left: 10,
      right: 10,
      bottom: 20,
      containLabel: true,
    },
    xAxis: {
      type: 'category',
      data: pendingData.map((d) => d.name),
      axisLine: { lineStyle: { color: '#e8e0d5' } },
      axisTick: { show: false },
      axisLabel: { color: '#666', fontSize: 12, fontWeight: 600 },
    },
    yAxis: {
      type: 'value',
      splitLine: { lineStyle: { color: '#f5f2ed', type: 'dashed' } },
      axisLabel: { color: '#999', fontSize: 11 },
      minInterval: 1,
    },
    series: [
      {
        type: 'bar',
        barWidth: '50%',
        data: pendingData.map((d) => ({
          value: d.value,
          itemStyle: {
            color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
              { offset: 0, color: d.color },
              { offset: 1, color: d.color + '88' },
            ]),
            borderRadius: [6, 6, 0, 0],
          },
        })),
        label: {
          show: true,
          position: 'top',
          color: '#666',
          fontSize: 13,
          fontWeight: 700,
        },
      },
    ],
  }
  barChart.setOption(option)
}

function handleResize() {
  pieChart?.resize()
  barChart?.resize()
}

// ── Stat card definitions ──
const statCards = [
  { key: 'users', label: '用户总数', color: '#5d4037', bg: 'linear-gradient(135deg, #f5f0eb 0%, #ede0d4 100%)', icon: 'User' },
  { key: 'routes', label: '路线数', color: '#1a7a44', bg: 'linear-gradient(135deg, #e8f5e9 0%, #c8e6d0 100%)', icon: 'MapLocation' },
  { key: 'products', label: '装备数', color: '#e67e22', bg: 'linear-gradient(135deg, #fef3e2 0%, #fde3c8 100%)', icon: 'ShoppingBag' },
  { key: 'buddies', label: '搭子招募', color: '#c0392b', bg: 'linear-gradient(135deg, #fdedec 0%, #fadbd8 100%)', icon: 'UserFilled' },
  { key: 'qa', label: '问答数', color: '#8d6e63', bg: 'linear-gradient(135deg, #f5f2ed 0%, #e8e0d5 100%)', icon: 'ChatDotSquare' },
] as Array<{ key: keyof DashboardStats; label: string; color: string; bg: string; icon: string }>

onMounted(() => {
  fetchDashboard()
  window.addEventListener('resize', handleResize)
})

onUnmounted(() => {
  window.removeEventListener('resize', handleResize)
  pieChart?.dispose()
  barChart?.dispose()
})
</script>

<template>
  <div class="admin-dashboard" v-loading="loading">
    <h1 class="page-title">仪表盘</h1>

    <!-- Stats Cards -->
    <div class="stats-grid">
      <div
        v-for="card in statCards"
        :key="card.key"
        class="stat-card"
        :style="{ background: card.bg }"
      >
        <div class="stat-icon" :style="{ background: card.color }">
          <el-icon :size="22" color="#fff"><component :is="card.icon" /></el-icon>
        </div>
        <div class="stat-info">
          <span class="stat-value">{{ stats ? stats[card.key] : '-' }}</span>
          <span class="stat-label">{{ card.label }}</span>
        </div>
      </div>
    </div>

    <!-- Charts Row -->
    <div class="charts-row">
      <!-- Content Distribution Pie -->
      <div class="chart-card chart-card-sm">
        <div class="chart-header">
          <h3>内容分布</h3>
          <span class="chart-subtitle">数据来源：API 实时统计</span>
        </div>
        <div ref="pieChartRef" class="chart-box"></div>
      </div>

      <!-- Pending Review Bar -->
      <div class="chart-card chart-card-sm">
        <div class="chart-header">
          <h3>待审核内容</h3>
          <el-button link type="primary" size="small" @click="router.push('/admin/review')">
            去审核 →
          </el-button>
        </div>
        <div ref="barChartRef" class="chart-box chart-box-bar"></div>
      </div>

      <!-- Overview Summary -->
      <div class="chart-card">
        <div class="chart-header">
          <h3>数据概览</h3>
          <span class="chart-subtitle">数据来源：API 实时统计</span>
        </div>
        <div class="overview-grid">
          <div class="overview-item">
            <div class="overview-dot" style="background: #1a7a44"></div>
            <div class="overview-info">
              <span class="overview-label">已发布路线</span>
              <span class="overview-value">{{ stats?.routes || 0 }} 条</span>
            </div>
          </div>
          <div class="overview-item">
            <div class="overview-dot" style="background: #e67e22"></div>
            <div class="overview-info">
              <span class="overview-label">在售装备</span>
              <span class="overview-value">{{ stats?.products || 0 }} 件</span>
            </div>
          </div>
          <div class="overview-item">
            <div class="overview-dot" style="background: #8d6e63"></div>
            <div class="overview-info">
              <span class="overview-label">二手在售</span>
              <span class="overview-value">{{ stats?.secondhand || 0 }} 件</span>
            </div>
          </div>
          <div class="overview-item">
            <div class="overview-dot" style="background: #c0392b"></div>
            <div class="overview-info">
              <span class="overview-label">招募中搭子</span>
              <span class="overview-value">{{ stats?.buddies || 0 }} 组</span>
            </div>
          </div>
          <div class="overview-item">
            <div class="overview-dot" style="background: #219a52"></div>
            <div class="overview-info">
              <span class="overview-label">已发布问答</span>
              <span class="overview-value">{{ stats?.qa || 0 }} 条</span>
            </div>
          </div>
          <div class="overview-item">
            <div class="overview-dot" style="background: #5d4037"></div>
            <div class="overview-info">
              <span class="overview-label">已支付订单</span>
              <span class="overview-value">{{ stats?.orders || 0 }} 笔</span>
            </div>
          </div>
          <div class="overview-item">
            <div class="overview-dot" style="background: #e67e22"></div>
            <div class="overview-info">
              <span class="overview-label">注册用户</span>
              <span class="overview-value">{{ stats?.users || 0 }} 人</span>
            </div>
          </div>
          <div class="overview-item">
            <div class="overview-dot" style="background: #c0392b"></div>
            <div class="overview-info">
              <span class="overview-label">待审核总计</span>
              <span class="overview-value">{{ (pending?.routes || 0) + (pending?.secondhand || 0) + (pending?.qa || 0) }} 条</span>
            </div>
          </div>
        </div>
      </div>
    </div>

    <!-- Quick Actions -->
    <div class="chart-card">
      <div class="chart-header">
        <h3>快捷操作</h3>
      </div>
      <div class="quick-actions">
        <div class="action-card" @click="router.push('/admin/review')">
          <div class="action-icon" style="background: #fef3e2; color: #e67e22">
            <el-icon :size="20"><DocumentChecked /></el-icon>
          </div>
          <div class="action-info">
            <strong>内容审核</strong>
            <p>审核待发布的路线、二手和问答</p>
          </div>
          <el-icon :size="16" color="#ccc"><ArrowRight /></el-icon>
        </div>
        <div class="action-card" @click="router.push('/admin/products')">
          <div class="action-icon" style="background: #e8f5e9; color: #1a7a44">
            <el-icon :size="20"><ShoppingBag /></el-icon>
          </div>
          <div class="action-info">
            <strong>商品管理</strong>
            <p>管理平台上架的商品信息</p>
          </div>
          <el-icon :size="16" color="#ccc"><ArrowRight /></el-icon>
        </div>
        <div class="action-card" @click="router.push('/admin/users')">
          <div class="action-icon" style="background: #f5f2ed; color: #8d6e63">
            <el-icon :size="20"><User /></el-icon>
          </div>
          <div class="action-info">
            <strong>用户管理</strong>
            <p>查看和管理平台注册用户</p>
          </div>
          <el-icon :size="16" color="#ccc"><ArrowRight /></el-icon>
        </div>
        <div class="action-card" @click="router.push('/admin/orders')">
          <div class="action-icon" style="background: #fdedec; color: #c0392b">
            <el-icon :size="20"><List /></el-icon>
          </div>
          <div class="action-info">
            <strong>订单管理</strong>
            <p>查看和处理用户订单</p>
          </div>
          <el-icon :size="16" color="#ccc"><ArrowRight /></el-icon>
        </div>
      </div>
    </div>

    <!-- ES Operations -->
    <div class="es-section">
      <div class="chart-header">
        <h3>搜索引擎维护</h3>
      </div>
      <div class="es-buttons">
        <el-button type="warning" :loading="syncing" @click="handleEsSync" size="large">
          <el-icon><Refresh /></el-icon> ES 数据同步
        </el-button>
        <el-button type="danger" :loading="rebuilding" @click="handleEsRebuild" size="large">
          <el-icon><RefreshRight /></el-icon> ES 索引重建
        </el-button>
      </div>
    </div>
  </div>
</template>

<style scoped>
.admin-dashboard {
  padding-bottom: 40px;
}

.page-title {
  font-size: 24px;
  font-weight: 700;
  margin: 0 0 24px;
  color: #1a1f2e;
}

/* Stats Grid */
.stats-grid {
  display: grid;
  grid-template-columns: repeat(5, 1fr);
  gap: 16px;
  margin-bottom: 24px;
}

.stat-card {
  padding: 20px;
  border-radius: 14px;
  display: flex;
  align-items: center;
  gap: 16px;
  transition: transform 0.2s, box-shadow 0.2s;
  cursor: default;
  border: 1px solid rgba(0, 0, 0, 0.04);
}

.stat-card:hover {
  transform: translateY(-2px);
  box-shadow: 0 6px 20px rgba(0, 0, 0, 0.08);
}

.stat-icon {
  width: 48px;
  height: 48px;
  border-radius: 12px;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.stat-info {
  display: flex;
  flex-direction: column;
}

.stat-value {
  font-size: 28px;
  font-weight: 800;
  color: #1a1f2e;
  line-height: 1.1;
}

.stat-label {
  font-size: 13px;
  color: #999;
  margin-top: 2px;
}

/* Charts */
.charts-row {
  display: grid;
  grid-template-columns: 1fr 1fr 1fr;
  gap: 20px;
  margin-bottom: 20px;
}

.chart-card {
  background: #fff;
  border-radius: 14px;
  padding: 20px;
  border: 1px solid #f0ebe0;
  transition: box-shadow 0.2s;
}

.chart-card:hover {
  box-shadow: 0 2px 16px rgba(0, 0, 0, 0.06);
}

.chart-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 16px;
}

.chart-header h3 {
  font-size: 16px;
  font-weight: 700;
  color: #1a1f2e;
  margin: 0;
}

.chart-subtitle {
  font-size: 11px;
  color: #bbb;
}

.chart-box {
  width: 100%;
  height: 280px;
}

.chart-box-bar {
  height: 220px;
}

/* Overview Grid */
.overview-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 12px;
}

.overview-item {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 14px;
  border-radius: 10px;
  background: #faf8f5;
  border: 1px solid #f0ebe0;
}

.overview-dot {
  width: 10px;
  height: 10px;
  border-radius: 50%;
  flex-shrink: 0;
}

.overview-info {
  display: flex;
  flex-direction: column;
}

.overview-label {
  font-size: 12px;
  color: #999;
}

.overview-value {
  font-size: 18px;
  font-weight: 700;
  color: #1a1f2e;
}

/* Quick Actions */
.quick-actions {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 12px;
}

.action-card {
  display: flex;
  align-items: center;
  gap: 14px;
  padding: 16px;
  border-radius: 12px;
  border: 1px solid #f0ebe0;
  cursor: pointer;
  transition: all 0.2s;
  background: #faf8f5;
}

.action-card:hover {
  background: #f5f2ed;
  border-color: #d5cdc0;
  transform: translateY(-1px);
}

.action-icon {
  width: 44px;
  height: 44px;
  border-radius: 10px;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.action-info {
  flex: 1;
}

.action-info strong {
  display: block;
  font-size: 14px;
  color: #1a1f2e;
  margin-bottom: 2px;
}

.action-info p {
  margin: 0;
  font-size: 12px;
  color: #999;
}

/* ES Section */
.es-section {
  background: #fff;
  border-radius: 14px;
  padding: 20px;
  border: 1px solid #f0ebe0;
}

.es-buttons {
  display: flex;
  gap: 12px;
  flex-wrap: wrap;
}

/* Responsive */
@media (max-width: 1200px) {
  .stats-grid {
    grid-template-columns: repeat(3, 1fr);
  }

  .charts-row {
    grid-template-columns: 1fr 1fr;
  }
}

@media (max-width: 768px) {
  .stats-grid {
    grid-template-columns: repeat(2, 1fr);
  }

  .charts-row {
    grid-template-columns: 1fr;
  }

  .quick-actions {
    grid-template-columns: 1fr;
  }
}
</style>
