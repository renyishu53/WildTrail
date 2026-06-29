<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ArrowLeft, ShoppingCart } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import { getProductDetail } from '../api/modules/products'
import { useAuthStore } from '../stores/auth'
import { useCartStore } from '../stores/cart'
import { getProductCategoryLabel, normalizeImages } from '../utils'
import type { Product } from '../types'

const route = useRoute()
const router = useRouter()
const cartStore = useCartStore()
const authStore = useAuthStore()

const detail = ref<Product | null>(null)
const loading = ref(true)
const quantity = ref(1)
const routeId = computed(() => {
  const id = route.params.id
  return Array.isArray(id) ? id[0] : id
})
const detailImages = computed(() => {
  if (!detail.value) return normalizeImages(null)
  return normalizeImages(detail.value.images || detail.value.image || detail.value.cover).slice(0, 3)
})

async function fetchDetail() {
  loading.value = true
  try {
    const res = await getProductDetail(routeId.value)
    detail.value = res.data.data
  } catch (e: any) {
    ElMessage.error(e.response?.data?.msg || e.message || '加载装备详情失败')
  } finally {
    loading.value = false
  }
}

async function handleAddToCart() {
  if (!detail.value) return
  if (!authStore.isLoggedIn) {
    ElMessage.warning('请先登录')
    router.push('/login')
    return
  }
  if (quantity.value > Number(detail.value.stock || 0)) {
    ElMessage.warning(`商品库存不足，当前库存 ${detail.value.stock || 0} 件`)
    quantity.value = Math.max(1, Number(detail.value.stock || 1))
    return
  }
  try {
    await cartStore.addToCart({
      product_id: detail.value.id,
      quantity: quantity.value,
    })
    ElMessage.success('已加入购物车')
  } catch (e: any) {
    ElMessage.error(e.response?.data?.msg || e.message || '加入购物车失败')
  }
}

function goToCart() {
  router.push('/cart')
}

function getStockStatus(stock: number | undefined): { text: string; type: string } {
  if (!stock || stock <= 0) return { text: '已售罄', type: 'danger' }
  if (stock < 10) return { text: `仅剩 ${stock} 件`, type: 'warning' }
  return { text: '有货', type: 'success' }
}

onMounted(() => fetchDetail())
</script>

<template>
  <div class="product-detail-page" v-loading="loading">
    <template v-if="detail">
      <div class="detail-toolbar">
        <el-button plain @click="router.push('/products')">
          <el-icon><ArrowLeft /></el-icon>
          返回装备列表
        </el-button>
      </div>

      <el-row :gutter="30">
        <el-col :md="12" :sm="24">
          <el-carousel height="420px" indicator-position="outside" class="detail-carousel">
            <el-carousel-item v-for="img in detailImages" :key="img">
              <el-image :src="img" fit="cover" :preview-src-list="detailImages" class="main-image" />
            </el-carousel-item>
          </el-carousel>
        </el-col>

        <el-col :md="12" :sm="24">
          <div class="product-info">
            <h1 class="product-name">{{ detail.name }}</h1>

            <div class="product-tags">
              <el-tag v-if="detail.category" type="primary" effect="plain">{{ getProductCategoryLabel(detail.category) }}</el-tag>
              <el-tag v-if="detail.stock !== undefined" :type="getStockStatus(detail.stock).type" effect="plain">
                {{ getStockStatus(detail.stock).text }}
              </el-tag>
            </div>

            <div class="price-section">
              <span class="price-label">价格</span>
              <span class="price-value"><span class="symbol">¥</span>{{ detail.price }}</span>
            </div>

            <div class="description-section">
              <h4>商品描述</h4>
              <p>{{ detail.description || '暂无描述' }}</p>
            </div>

            <div v-if="(detail.stock || 0) > 0" class="action-section">
              <div class="quantity-row">
                <span class="qty-label">数量</span>
                <el-input-number v-model="quantity" :min="1" :max="detail.stock || 99" size="large" />
              </div>

              <div class="btn-row">
                <el-button type="primary" size="large" @click="handleAddToCart">
                  <el-icon><ShoppingCart /></el-icon>
                  加入购物车
                </el-button>
                <el-button size="large" @click="goToCart">去购物车</el-button>
              </div>
            </div>

            <div v-if="detail.bundle_info" class="bundle-section">
              <el-alert title="套装信息" :description="detail.bundle_info" type="success" :closable="false" show-icon />
            </div>
          </div>
        </el-col>
      </el-row>
    </template>

    <el-empty v-if="!loading && !detail" description="装备不存在" />
  </div>
</template>

<style scoped>
.product-detail-page {
  padding-bottom: 40px;
}

.detail-toolbar {
  margin-bottom: 16px;
}

.detail-carousel {
  width: 100%;
}

.main-image {
  width: 100%;
  height: 420px;
  border-radius: 12px;
  object-fit: cover;
}

.product-info {
  padding: 10px 0;
}

.product-name {
  font-size: 26px;
  font-weight: 700;
  margin: 0 0 14px;
  color: #1a1a1a;
}

.product-tags {
  display: flex;
  gap: 8px;
  margin-bottom: 20px;
}

.price-section {
  background: #fef0f0;
  padding: 20px;
  border-radius: 8px;
  margin-bottom: 20px;
  display: flex;
  align-items: baseline;
  gap: 12px;
}

.price-label {
  font-size: 14px;
  color: #999;
}

.price-value {
  color: #f56c6c;
  font-size: 36px;
  font-weight: 800;
}

.price-value .symbol {
  font-size: 20px;
}

.description-section {
  margin-bottom: 24px;
}

.description-section h4 {
  font-size: 15px;
  color: #333;
  margin: 0 0 8px;
}

.description-section p {
  color: #666;
  line-height: 1.7;
  font-size: 14px;
  margin: 0;
}

.action-section {
  margin-bottom: 20px;
}

.quantity-row {
  display: flex;
  align-items: center;
  gap: 16px;
  margin-bottom: 16px;
}

.qty-label {
  font-size: 14px;
  color: #666;
}

.btn-row {
  display: flex;
  gap: 12px;
}

.bundle-section {
  margin-top: 20px;
}
</style>
