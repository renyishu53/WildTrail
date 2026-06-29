<script setup lang="ts">
import { ref, onMounted, onUnmounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { getOrderDetail } from '../api/modules/orders'

const route = useRoute()
const router = useRouter()

const orderId = ref<string>('')
const tradeStatus = ref<string>('')
const loading = ref<boolean>(true)
const orderStatus = ref<string>('')
const pollingTimer = ref<number | null>(null)
const pollCount = ref<number>(0)
const maxPollCount = 10
const autoRedirectTimer = ref<number | null>(null)
const PENDING_PAYMENT_ORDER_KEY = 'pending_payment_order_id'

onMounted(async () => {
  // 支付宝同步回调参数: out_trade_no, trade_status
  orderId.value = (route.query.out_trade_no as string) || (route.query.order_id as string) || sessionStorage.getItem(PENDING_PAYMENT_ORDER_KEY) || ''
  tradeStatus.value = (route.query.trade_status as string) || ''

  if (tradeStatus.value === 'TRADE_SUCCESS' || tradeStatus.value === 'TRADE_FINISHED') {
    orderStatus.value = 'success'
  } else if (tradeStatus.value === 'TRADE_CLOSED') {
    orderStatus.value = 'closed'
  } else {
    orderStatus.value = 'pending'
  }

  loading.value = false

  // 开始轮询验证订单状态
  await verifyOrderStatus()
  if (orderStatus.value === 'pending') startPolling()
})

async function verifyOrderStatus() {
  if (!orderId.value) return

  try {
    const res = await getOrderDetail(orderId.value)
    const order = res.data?.data
    const backendStatus = order?.status

    if (backendStatus === 'paid') {
      orderStatus.value = 'success'
      sessionStorage.removeItem(PENDING_PAYMENT_ORDER_KEY)
      stopPolling()
      // 支付成功后 5 秒自动跳转到订单列表
      startAutoRedirect(5)
    } else if (backendStatus === 'timeout' || backendStatus === 'cancelled') {
      orderStatus.value = backendStatus
      sessionStorage.removeItem(PENDING_PAYMENT_ORDER_KEY)
      stopPolling()
    }
  } catch (e) {
    // 轮询失败不报错，继续重试
    console.warn('订单状态查询失败')
  }
}

function startPolling() {
  pollCount.value = 0
  pollingTimer.value = window.setInterval(async () => {
    pollCount.value++
    await verifyOrderStatus()

    if (pollCount.value >= maxPollCount) {
      stopPolling()
    }
  }, 3000) // 每3秒轮询一次
}

function stopPolling() {
  if (pollingTimer.value) {
    clearInterval(pollingTimer.value)
    pollingTimer.value = null
  }
}

function startAutoRedirect(seconds: number) {
  let remaining = seconds
  autoRedirectTimer.value = window.setInterval(() => {
    remaining--
    if (remaining <= 0) {
      stopAutoRedirect()
      router.push('/orders')
    }
  }, 1000)
}

function stopAutoRedirect() {
  if (autoRedirectTimer.value) {
    clearInterval(autoRedirectTimer.value)
    autoRedirectTimer.value = null
  }
}

onUnmounted(() => {
  stopPolling()
  stopAutoRedirect()
})

function goOrders() {
  stopAutoRedirect()
  router.push('/orders')
}

function goHome() {
  stopAutoRedirect()
  router.push('/')
}

function goProducts() {
  stopAutoRedirect()
  router.push('/products')
}
</script>

<template>
  <div class="payment-result-page">
    <div class="result-container">
      <!-- 支付成功 -->
      <div v-if="orderStatus === 'success'" class="result-card success">
        <el-icon class="result-icon" :size="80" color="#67c23a">
          <CircleCheckFilled />
        </el-icon>
        <h2 class="result-title">支付成功</h2>
        <p class="result-desc">订单 {{ orderId }} 已支付成功</p>
        <div class="auto-redirect-hint">
          <el-icon><Clock /></el-icon>
          <span>支付成功，即将跳转至订单列表...</span>
        </div>
        <div class="result-actions">
          <el-button type="primary" @click="goOrders">
            <el-icon><Document /></el-icon>
            查看订单详情
          </el-button>
          <el-button type="success" @click="goProducts">
            <el-icon><ShoppingCart /></el-icon>
            继续购物
          </el-button>
          <el-button @click="goHome">
            <el-icon><HomeFilled /></el-icon>
            返回首页
          </el-button>
        </div>
      </div>

      <!-- 订单已超时/取消 -->
      <div v-else-if="orderStatus === 'timeout' || orderStatus === 'cancelled'" class="result-card closed">
        <el-icon class="result-icon" :size="80" color="#909399">
          <CircleCloseFilled />
        </el-icon>
        <h2 class="result-title">{{ orderStatus === 'timeout' ? '订单已超时' : '订单已取消' }}</h2>
        <p class="result-desc">订单 {{ orderId }} {{ orderStatus === 'timeout' ? '支付超时' : '已取消' }}，请重新下单</p>
        <div class="result-actions">
          <el-button type="primary" @click="goProducts">
            <el-icon><ShoppingCart /></el-icon>
            继续购物
          </el-button>
          <el-button @click="goHome">
            <el-icon><HomeFilled /></el-icon>
            返回首页
          </el-button>
        </div>
      </div>

      <!-- 支付中/未知状态 -->
      <div v-else class="result-card pending">
        <el-icon class="result-icon" :size="80" color="#e6a23c">
          <Loading />
        </el-icon>
        <h2 class="result-title">支付结果确认中</h2>
        <p class="result-desc">订单 {{ orderId }} 支付结果确认中，请稍后查看订单状态</p>
        <p class="polling-hint" v-if="pollCount < maxPollCount">正在验证支付状态... ({{ pollCount }}/{{ maxPollCount }})</p>
        <div class="result-actions">
          <el-button type="primary" @click="goOrders">
            <el-icon><Document /></el-icon>
            查看订单详情
          </el-button>
          <el-button @click="goHome">
            <el-icon><HomeFilled /></el-icon>
            返回首页
          </el-button>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.payment-result-page {
  min-height: 100vh;
  display: flex;
  align-items: center;
  justify-content: center;
  background: #f5f7fa;
}

.result-container {
  width: 100%;
  max-width: 500px;
  padding: 20px;
}

.result-card {
  background: #fff;
  border-radius: 12px;
  padding: 60px 40px;
  text-align: center;
  box-shadow: 0 2px 12px rgba(0, 0, 0, 0.08);
}

.result-icon {
  margin-bottom: 20px;
}

.result-title {
  font-size: 24px;
  font-weight: 600;
  margin: 0 0 12px;
  color: #303133;
}

.result-desc {
  font-size: 14px;
  color: #909399;
  margin: 0 0 20px;
}

.auto-redirect-hint {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  font-size: 13px;
  color: #67c23a;
  margin-bottom: 24px;
}

.polling-hint {
  font-size: 12px;
  color: #e6a23c;
  margin: -10px 0 20px;
}

.result-actions {
  display: flex;
  gap: 12px;
  justify-content: center;
  flex-wrap: wrap;
}
</style>
