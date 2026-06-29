<script setup lang="ts">
import { computed, ref, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { getSecondhandDetail } from '../api/modules/secondhand'
import { useCartStore } from '../stores/cart'
import { useAuthStore } from '../stores/auth'
import { ElMessage } from 'element-plus'
import { ArrowLeft, ShoppingCart, UserFilled, ChatDotRound } from '@element-plus/icons-vue'
import PrivateMessageDialog from '../components/PrivateMessageDialog.vue'
import { normalizeImages } from '../utils'
import type { SecondhandItem } from '../types'

const route = useRoute()
const router = useRouter()
const cartStore = useCartStore()
const authStore = useAuthStore()

const detail = ref<SecondhandItem | null>(null)
const loading = ref<boolean>(true)
const quantity = ref<number>(1)
const messageDialogVisible = ref(false)
const messageTarget = ref<Record<string, any> | null>(null)
const routeId = computed(() => {
  const id = route.params.id
  return Array.isArray(id) ? id[0] : id
})
const detailImages = computed(() => {
  if (!detail.value) return normalizeImages(null)
  return normalizeImages(detail.value.images || detail.value.image || detail.value.cover).slice(0, 3)
})
const isSeller = computed(() => {
  if (!authStore.isLoggedIn || !detail.value) return false
  return authStore.user?.id === detail.value.seller_id
})

async function fetchDetail() {
  loading.value = true
  try {
    const res = await getSecondhandDetail(routeId.value)
    detail.value = res.data.data
  } catch (e: any) {
    ElMessage.error(e.response?.data?.msg || e.message || '加载二手装备详情失败')
  } finally {
    loading.value = false
  }
}

function getCategoryLabel(category: string): string {
  const map: Record<string, string> = {
    clothing: '服装',
    protection: '防护',
    camping: '露营',
    food: '食物',
  }
  return map[category] || category
}

function getConditionLabel(condition: string): string {
  const map: Record<string, string> = { like_new: '几乎全新', good: '良好', fair: '一般', worn: '有磨损' }
  return map[condition] || condition
}

function getConditionType(condition: string): string {
  const map: Record<string, string> = { like_new: 'success', good: '', fair: 'warning', worn: 'danger' }
  return map[condition] || 'info'
}

function openPrivateMessage() {
  if (!authStore.isLoggedIn) {
    ElMessage.warning('请先登录')
    router.push('/login')
    return
  }
  if (!detail.value) return
  messageTarget.value = {
    user_id: detail.value.seller_id,
    username: detail.value.seller_name || '卖家',
    avatar: (detail.value as any).seller_avatar || '',
  }
  messageDialogVisible.value = true
}

async function handleAddToCart() {
  if (!detail.value) return
  if (!authStore.isLoggedIn) {
    ElMessage.warning('请先登录')
    router.push('/login')
    return
  }
  if (isSeller.value) {
    ElMessage.warning('不能购买自己发布的商品')
    return
  }
  const stock = detail.value.stock || 0
  if (quantity.value > stock) {
    ElMessage.warning(`库存不足，当前仅剩 ${stock} 件`)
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

onMounted(() => fetchDetail())
</script>

<template>
  <div class="secondhand-detail-page" v-loading="loading">
    <template v-if="detail">
      <div class="detail-toolbar">
        <el-button plain @click="router.push('/secondhand')">
          <el-icon><ArrowLeft /></el-icon>
          返回二手页面
        </el-button>
      </div>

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
              <el-tag v-if="detail.category" type="primary" effect="plain">{{ getCategoryLabel(detail.category) }}</el-tag>
              <el-tag v-if="detail.condition" :type="getConditionType(detail.condition)" effect="plain">
                {{ getConditionLabel(detail.condition) }}
              </el-tag>
              <el-tag type="warning" effect="plain">二手</el-tag>
              <el-tag v-if="detail.status === 'sold'" type="danger" effect="dark">已卖出</el-tag>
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
                  :max="detail?.stock || 1"
                  size="large"
                />
              </div>

              <div class="btn-row">
                <el-button v-if="!isSeller && detail.status !== 'sold'" type="primary" size="large" @click="handleAddToCart">
                  <el-icon><ShoppingCart /></el-icon> 加入购物车
                </el-button>
                <el-button v-else-if="detail.status === 'sold'" size="large" disabled>该商品已卖出</el-button>
                <el-button v-else size="large" disabled>这是您发布的商品</el-button>
                <el-button size="large" @click="goToCart">去购物车</el-button>
              </div>
            </div>

            <div class="description-section">
              <h4>商品描述</h4>
              <p>{{ detail.description || '暂无描述' }}</p>
            </div>

            <div class="seller-section">
              <h4>卖家信息</h4>
              <div class="seller-info-row">
                <el-avatar class="clickable-avatar" :size="48" :src="(detail as any).seller_avatar || ''" @click="openPrivateMessage">
                  <el-icon><UserFilled /></el-icon>
                </el-avatar>
                <div class="seller-info-text">
                  <span class="seller-name">{{ detail.seller_name || '未知' }}</span>
                  <span class="seller-id">ID: {{ detail.seller_id }}</span>
                </div>
                <el-button type="primary" size="small" @click="openPrivateMessage" :disabled="isSeller">
                  <el-icon><ChatDotRound /></el-icon> 联系卖家
                </el-button>
              </div>
              <div class="seller-info-grid">
                <div class="seller-info-item">
                  <span class="seller-label">发布时间</span>
                  <span class="seller-value">{{ detail.created_at || '未知' }}</span>
                </div>
              </div>
            </div>
          </div>
        </el-col>
      </el-row>
    </template>

    <el-empty v-if="!loading && !detail" description="装备不存在">
      <el-button type="primary" @click="router.push('/secondhand')">返回二手列表</el-button>
    </el-empty>
    <PrivateMessageDialog v-model="messageDialogVisible" :target-user="messageTarget" />
  </div>
</template>

<style scoped>
.secondhand-detail-page {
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

.stock-tip {
  font-size: 12px;
  color: #e6a23c;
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
  margin: 0 0 12px;
}

.seller-info-row {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-bottom: 12px;
}

.clickable-avatar {
  cursor: pointer;
  flex-shrink: 0;
  transition: transform 0.2s ease, box-shadow 0.2s ease;
}

.clickable-avatar:hover {
  transform: translateY(-1px);
  box-shadow: 0 4px 12px rgba(64, 158, 255, 0.22);
}

.seller-info-text {
  display: flex;
  flex-direction: column;
  gap: 2px;
  flex: 1;
}

.seller-name {
  font-size: 15px;
  font-weight: 600;
  color: #333;
}

.seller-id {
  font-size: 12px;
  color: #999;
}

.seller-info-grid {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.seller-info-item {
  display: flex;
  align-items: center;
  gap: 10px;
}

.seller-label {
  font-size: 13px;
  color: #999;
  min-width: 80px;
}

.seller-value {
  font-size: 14px;
  color: #333;
}
</style>
