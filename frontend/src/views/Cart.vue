<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { payOrder } from '../api/modules/payment'
import { useAuthStore } from '../stores/auth'
import { useCartStore } from '../stores/cart'
import { firstImage } from '../utils'
import type { OrderItem } from '../types'

const router = useRouter()
const cartStore = useCartStore()
const authStore = useAuthStore()

if (authStore.isAdmin) {
  router.replace('/admin')
}

const loading = ref(false)
const checkedIds = ref<Array<number | string>>([])

function itemId(item: OrderItem): number | string {
  return item.product_id || item.id || ''
}

function itemImage(item: OrderItem): string {
  return firstImage(item.image || item.images || item.cover)
}

function goToItem(item: OrderItem) {
  const id = item.product_id || item.id
  if (!id) return
  router.push(item.is_secondhand ? `/secondhand/${id}` : `/products/${id}`)
}

async function loadCart() {
  loading.value = true
  try {
    await cartStore.fetchCart()
  } catch (e: any) {
    ElMessage.error(e.response?.data?.msg || e.message || '加载购物车失败')
  } finally {
    loading.value = false
  }
}

const availableItems = computed(() => cartStore.items.filter((item) => !(item as Record<string, any>).sold))

const isAllChecked = computed({
  get() {
    return availableItems.value.length > 0 && checkedIds.value.length === availableItems.value.length
  },
  set(val: boolean) {
    checkedIds.value = val ? availableItems.value.map(itemId) : []
  },
})

const checkedTotal = computed(() => {
  return cartStore.items
    .filter((item) => checkedIds.value.includes(itemId(item)))
    .reduce((sum, item) => sum + item.price * item.quantity, 0)
    .toFixed(2)
})

async function handleIncrease(item: OrderItem) {
  const stock = Number((item as Record<string, any>).stock || 0)
  if (stock > 0 && item.quantity >= stock) {
    ElMessage.warning(`商品库存不足，当前库存 ${stock} 件`)
    return
  }
  try {
    await cartStore.updateQuantity(itemId(item), item.quantity + 1)
  } catch (e: any) {
    ElMessage.error(e.response?.data?.msg || e.message || '更新数量失败')
  }
}

async function handleDecrease(item: OrderItem) {
  if (item.quantity <= 1) return
  try {
    await cartStore.updateQuantity(itemId(item), item.quantity - 1)
  } catch (e: any) {
    ElMessage.error(e.response?.data?.msg || e.message || '更新数量失败')
  }
}

async function handleQtyChange(item: OrderItem, val: number) {
  if (!val || val < 1) {
    item.quantity = 1
    await cartStore.updateQuantity(itemId(item), 1)
    return
  }
  const stock = Number((item as Record<string, any>).stock || 0)
  if (stock > 0 && val > stock) {
    ElMessage.warning(`商品库存不足，当前库存 ${stock} 件`)
    item.quantity = stock
    await cartStore.updateQuantity(itemId(item), stock)
    return
  }
  try {
    await cartStore.updateQuantity(itemId(item), val)
  } catch (e: any) {
    ElMessage.error(e.response?.data?.msg || e.message || '更新数量失败')
  }
}

async function handleRemove(item: OrderItem) {
  const id = itemId(item)
  await cartStore.removeItem(id)
  checkedIds.value = checkedIds.value.filter((checkedId) => checkedId !== id)
}

async function handleCheckout() {
  if (checkedIds.value.length === 0) {
    ElMessage.warning('请选择要结算的商品')
    return
  }

  try {
    const order = await cartStore.checkout(checkedIds.value)
    const orderId = order?.id

    if (!orderId) {
      ElMessage.error('订单创建失败')
      return
    }

    const payRes = await payOrder(orderId)
    const payUrl = payRes.data?.data?.pay_url as string | undefined

    if (payUrl) {
      sessionStorage.setItem('pending_payment_order_id', String(orderId))
      window.location.href = payUrl
    } else {
      ElMessage.error('获取支付链接失败')
    }
  } catch (e: any) {
    ElMessage.error(e.response?.data?.msg || e.message || '下单失败')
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

    <el-card v-loading="loading" shadow="never">
      <el-table v-if="cartStore.items.length" :data="cartStore.items" style="width: 100%">
        <el-table-column width="50">
          <template #header>
            <el-checkbox v-model="isAllChecked" :indeterminate="checkedIds.length > 0 && !isAllChecked" />
          </template>
          <template #default="{ row }">
            <el-checkbox
              :model-value="checkedIds.includes(itemId(row))"
              :disabled="row.sold === true"
              @change="(val: string | number | boolean) => {
                const id = itemId(row)
                if (val) checkedIds.push(id)
                else checkedIds = checkedIds.filter((checkedId) => checkedId !== id)
              }"
            />
          </template>
        </el-table-column>

        <el-table-column label="商品图片" width="100">
          <template #default="{ row }">
            <el-image :src="itemImage(row)" fit="cover" style="width: 70px; height: 70px; border-radius: 6px" />
          </template>
        </el-table-column>

        <el-table-column label="名称" min-width="160">
          <template #default="{ row }">
            <div class="name-cell">
              <el-button link type="primary" class="product-name-link" @click="goToItem(row)">
                {{ row.name || row.product_name }}
              </el-button>
              <el-tag v-if="row.sold" type="danger" size="small" effect="dark">已卖出</el-tag>
            </div>
          </template>
        </el-table-column>

        <el-table-column label="单价" width="100">
          <template #default="{ row }">
            <span class="price">¥{{ row.price }}</span>
          </template>
        </el-table-column>

        <el-table-column label="数量" width="180">
          <template #default="{ row }">
            <div class="qty-control">
              <el-button size="small" :disabled="row.quantity <= 1" @click="handleDecrease(row)">-</el-button>
              <el-input
                v-model.number="row.quantity"
                size="small"
                class="qty-input"
                @change="(val: number | string) => handleQtyChange(row, Number(val))"
              />
              <el-button size="small" :disabled="row.stock !== undefined && row.quantity >= row.stock" @click="handleIncrease(row)">+</el-button>
            </div>
            <div v-if="row.stock !== undefined" class="stock-hint">库存 {{ row.stock }}</div>
          </template>
        </el-table-column>

        <el-table-column label="小计" width="100">
          <template #default="{ row }">
            <span class="subtotal">¥{{ (row.price * row.quantity).toFixed(2) }}</span>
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

      <div v-if="cartStore.items.length" class="bottom-bar">
        <div class="bottom-left">
          <el-checkbox v-model="isAllChecked">全选</el-checkbox>
        </div>
        <div class="bottom-right">
          <span class="total-label">已选商品合计</span>
          <span class="total-price">¥{{ checkedTotal }}</span>
          <el-button type="danger" size="large" :disabled="checkedIds.length === 0" style="margin-left: 20px" @click="handleCheckout">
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

.name-cell {
  display: flex;
  align-items: center;
  gap: 8px;
}

.product-name-link {
  padding: 0;
  min-height: auto;
  white-space: normal;
  text-align: left;
}

.qty-control {
  display: flex;
  align-items: center;
  gap: 4px;
}

.qty-input {
  width: 60px;
}

.qty-input :deep(.el-input__inner) {
  text-align: center;
  padding: 0 4px;
}

.stock-hint {
  margin-top: 4px;
  color: #999;
  font-size: 12px;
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
