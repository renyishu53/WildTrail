<script setup lang="ts">
import { ref, onMounted, computed } from 'vue'
import { useRouter } from 'vue-router'
import { useCartStore } from '../stores/cart'
import { useAuthStore } from '../stores/auth'
import { payOrder } from '../api/modules/payment'
import { ElMessage } from 'element-plus'

const router = useRouter()
const cartStore = useCartStore()
const authStore = useAuthStore()

// Admin users should not access cart
if (authStore.isAdmin) {
  router.replace('/admin')
}

const loading = ref<boolean>(false)
const checkedIds = ref<Array<number | string>>([])

async function loadCart() {
  loading.value = true
  try {
    await cartStore.fetchCart()
  } catch (e) {
    ElMessage.error(e.response?.data?.msg || e.message || '加载购物车失败')
  } finally {
    loading.value = false
  }
}

const isAllChecked = computed({
  get() {
    return cartStore.items.length > 0 && checkedIds.value.length === cartStore.items.length
  },
  set(val) {
    if (val) {
      checkedIds.value = cartStore.items.map((item) => item.product_id || item.id)
    } else {
      checkedIds.value = []
    }
  },
})

const checkedTotal = computed(() => {
  return cartStore.items
    .filter((item) => checkedIds.value.includes(item.product_id || item.id))
    .reduce((sum, item) => sum + item.price * item.quantity, 0)
    .toFixed(2)
})

async function handleIncrease(item: OrderItem) {
  await cartStore.updateQuantity(item.product_id || item.id, item.quantity + 1)
}

async function handleDecrease(item: OrderItem) {
  if (item.quantity <= 1) return
  await cartStore.updateQuantity(item.product_id || item.id, item.quantity - 1)
}

async function handleRemove(item: OrderItem) {
  await cartStore.removeItem(item.product_id || item.id)
  checkedIds.value = checkedIds.value.filter((id) => id !== (item.product_id || item.id))
}

async function handleCheckout() {
  if (checkedIds.value.length === 0) {
    ElMessage.warning('请选择要结算的商品')
    return
  }
  try {
    // Step 1: 创建订单
    const order = await cartStore.checkout()
    const orderId = order?.id || order?.data?.id

    if (!orderId) {
      ElMessage.error('订单创建失败')
      return
    }

    // Step 2: get Alipay payment form
    const payRes = await payOrder(orderId)
    const payForm = payRes.data?.pay_form || payRes.data?.data?.pay_form

    if (payForm) {
      // Step 3: render Alipay form (auto-submit to Alipay)
      document.open()
      document.close()
      document.write(payForm)
    } else {
      ElMessage.error('获取支付链接失败')
    }
  } catch (e: unknown) {
    const err = e as { response?: { data?: { msg?: string } }; message?: string }
    ElMessage.error(err.response?.data?.msg || err.message || '下单失败')
  }
}

onMounted(() => loadCart())
</script>

<template>
  <div class="cart-page">
    <div class="page-header">
      <h1 class="page-title">购物车</h1>
      <el-button link type="danger" @click="cartStore.clearAll()">清空购物车</el-button>
    </div>

    <el-card shadow="never" v-loading="loading">
      <!-- Cart Table -->
      <el-table :data="cartStore.items" style="width: 100%" v-if="cartStore.items.length">
        <el-table-column width="50">
          <template #header>
            <el-checkbox v-model="isAllChecked" :indeterminate="checkedIds.length > 0 && !isAllChecked" />
          </template>
          <template #default="{ row }">
            <el-checkbox
              :model-value="checkedIds.includes(row.product_id || row.id)"
              @change="(val) => {
                const id = row.product_id || row.id
                if (val) checkedIds.push(id)
                else checkedIds = checkedIds.filter((i) => i !== id)
              }"
            />
          </template>
        </el-table-column>

        <el-table-column label="商品图片" width="100">
          <template #default="{ row }">
            <el-image
              :src="row.image || row.cover || '/placeholder.svg'"
              fit="cover"
              style="width: 70px; height: 70px; border-radius: 6px"
            />
          </template>
        </el-table-column>

        <el-table-column label="名称" min-width="160">
          <template #default="{ row }">
            {{ row.name || row.product_name }}
          </template>
        </el-table-column>

        <el-table-column label="单价" width="100">
          <template #default="{ row }">
            <span class="price">￥{{ row.price }}</span>
          </template>
        </el-table-column>

        <el-table-column label="数量" width="160">
          <template #default="{ row }">
            <div class="qty-control">
              <el-button size="small" :disabled="row.quantity <= 1" @click="handleDecrease(row)">-</el-button>
              <span class="qty-value">{{ row.quantity }}</span>
              <el-button size="small" @click="handleIncrease(row)">+</el-button>
            </div>
          </template>
        </el-table-column>

        <el-table-column label="小计" width="100">
          <template #default="{ row }">
            <span class="subtotal">￥{{ (row.price * row.quantity).toFixed(2) }}</span>
          </template>
        </el-table-column>

        <el-table-column label="操作" width="80">
          <template #default="{ row }">
            <el-button link type="danger" @click="handleRemove(row)">删除</el-button>
          </template>
        </el-table-column>
      </el-table>

      <el-empty v-if="!loading && cartStore.items.length === 0" description="购物车是空的">
        <el-button type="primary" @click="router.push('/products')">去逛逛</el-button>
      </el-empty>

      <!-- Bottom Bar -->
      <div v-if="cartStore.items.length" class="bottom-bar">
        <div class="bottom-left">
          <el-checkbox v-model="isAllChecked">全选</el-checkbox>
        </div>
        <div class="bottom-right">
          <span class="total-label">已选商品合计:</span>
          <span class="total-price">￥{{ checkedTotal }}</span>
          <el-button
            type="danger"
            size="large"
            :disabled="checkedIds.length === 0"
            @click="handleCheckout"
            style="margin-left: 20px"
          >
            去结算
          </el-button>
        </div>
      </div>
    </el-card>
  </div>
</template>

<style scoped>
.cart-page {
  padding-bottom: 40px;
}

.page-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 20px;
}

.page-title {
  font-size: 26px;
  font-weight: 700;
  margin: 0;
  color: #333;
}

.price {
  color: #f56c6c;
  font-weight: 500;
}

.qty-control {
  display: flex;
  align-items: center;
  gap: 8px;
}

.qty-value {
  min-width: 30px;
  text-align: center;
  font-size: 15px;
}

.subtotal {
  color: #f56c6c;
  font-weight: 600;
}

.bottom-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-top: 20px;
  padding-top: 20px;
  border-top: 2px solid #1a7a44;
}

.bottom-right {
  display: flex;
  align-items: center;
}

.total-label {
  font-size: 14px;
  color: #666;
}

.total-price {
  font-size: 24px;
  font-weight: 700;
  color: #f56c6c;
  margin-left: 10px;
}
</style>
