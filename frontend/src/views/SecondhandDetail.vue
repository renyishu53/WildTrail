<script setup lang="ts">
import { computed, ref, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { getSecondhandDetail } from '../api/modules/secondhand'
import { useCartStore } from '../stores/cart'
import { useAuthStore } from '../stores/auth'
import { ElMessage } from 'element-plus'
import { normalizeImages } from '../utils'

const route = useRoute()
const router = useRouter()
const cartStore = useCartStore()
const authStore = useAuthStore()

const detail = ref<Record<string, unknown>>({})
const loading = ref<boolean>(true)
const quantity = ref<number>(1)
const detailImages = computed(() => normalizeImages(detail.value.images || detail.value.image || detail.value.cover).slice(0, 3))

async function fetchDetail() {
  loading.value = true
  try {
    const res = await getSecondhandDetail(route.params.id)
    detail.value = res.data.data
  } catch (e) {
    ElMessage.error(e.response?.data?.msg || e.message || '加载二手装备详情失败')
  } finally {
    loading.value = false
  }
}

function getConditionLabel(condition: string): string {
  const map: Record<string, string> = { like_new: '几乎全新', good: '良好', fair: '一般', worn: '有磨损' }
  return map[condition] || condition
}

function getConditionType(condition: string): string {
  const map: Record<string, string> = { like_new: 'success', good: '', fair: 'warning', worn: 'danger' }
  return map[condition] || 'info'
}

async function handleAddToCart() {
  if (!authStore.isLoggedIn) {
    ElMessage.warning('请先登录')
    router.push('/login')
    return
  }
  try {
    await cartStore.addToCart({
      product_id: detail.value.id,
      quantity: quantity.value,
    })
    ElMessage.success('已加入购物车')
  } catch (e) {
    ElMessage.error(e.response?.data?.msg || e.message || '加入购物车失败')
  }
}

function goToCart() {
  router.push('/cart')
}

onMounted(() => fetchDetail())
</script>

<template>
  <div class="secondhand-detail-page" v-loading="loading">
    <template v-if="detail">
      <el-row :gutter="30">
        <!-- Images -->
        <el-col :md="12" :sm="24">
          <el-carousel height="420px" indicator-position="outside" class="detail-carousel">
            <el-carousel-item v-for="img in detailImages" :key="img">
              <el-image
                :src="img"
                fit="cover"
                :preview-src-list="detailImages"
                class="main-image"
              />
            </el-carousel-item>
          </el-carousel>
        </el-col>

        <!-- Info -->
        <el-col :md="12" :sm="24">
          <div class="product-info">
            <h1 class="product-name">{{ detail.name }}</h1>

            <div class="product-tags">
              <el-tag v-if="detail.category" type="primary" effect="plain">{{ detail.category }}</el-tag>
              <el-tag v-if="detail.condition" :type="getConditionType(detail.condition)" effect="plain">
                {{ getConditionLabel(detail.condition) }}
              </el-tag>
              <el-tag type="warning" effect="plain">二手</el-tag>
            </div>

            <div class="price-section">
              <span class="price-label">价格</span>
              <span class="price-value">
                <span class="symbol">￥</span>{{ detail.price }}
              </span>
            </div>

            <div class="action-section">
              <div class="quantity-row">
                <span class="qty-label">数量</span>
                <el-input-number
                  v-model="quantity"
                  :min="1"
                  :max="99"
                  size="large"
                />
              </div>

              <div class="btn-row">
                <el-button type="primary" size="large" @click="handleAddToCart">
                  <el-icon><ShoppingCart /></el-icon> 加入购物车
                </el-button>
                <el-button size="large" @click="goToCart">去购物车</el-button>
              </div>
            </div>

            <div class="description-section">
              <h4>商品描述</h4>
              <p>{{ detail.description || '暂无描述' }}</p>
            </div>

            <div class="seller-section">
              <h4>卖家信息</h4>
              <p>卖家 ID: {{ detail.seller_id }}</p>
            </div>
          </div>
        </el-col>
      </el-row>
    </template>

    <el-empty v-if="!loading && !detail" description="装备不存在">
      <el-button type="primary" @click="router.push('/secondhand')">返回二手列表</el-button>
    </el-empty>
  </div>
</template>

<style scoped>
.secondhand-detail-page {
  padding-bottom: 40px;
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

.seller-section {
  margin-bottom: 20px;
  padding: 16px;
  background: #f5f7fa;
  border-radius: 8px;
}

.seller-section h4 {
  font-size: 15px;
  color: #333;
  margin: 0 0 8px;
}

.seller-section p {
  color: #666;
  font-size: 14px;
  margin: 0;
}
</style>
