<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { getRoutes } from '../api/modules/routes'
import { getProducts } from '../api/modules/products'
import { getBuddies } from '../api/modules/buddy'
import { ElMessage } from 'element-plus'
import LikeIcon from '../components/LikeIcon.vue'
import { firstImage, getDifficultyLabel, getDifficultyType, getBuddyStatusLabel, getProductCategoryLabel, getFitnessLevelLabel, uniqueById } from '../utils'
import type { Route, Product, Buddy } from '../types'

const router = useRouter()

const keyword = ref<string>('')
const hotRoutes = ref<Route[]>([])
const featuredProducts = ref<Product[]>([])
const latestBuddies = ref<Buddy[]>([])
const loading = ref<boolean>(false)

function search(): void {
  const kw = keyword.value.trim()
  if (kw) {
    router.push({ path: '/routes', query: { keyword: kw } })
  } else {
    router.push('/routes')
  }
}

function handleKeydown(e: KeyboardEvent): void {
  if (e.key === 'Enter') search()
}

async function loadData(): Promise<void> {
  loading.value = true
  try {
    const [routesRes, productsRes, buddiesRes] = await Promise.all([
      getRoutes({ page: 1, page_size: 4 }),
      getProducts({ page: 1, page_size: 4 }),
      getBuddies({ page: 1, page_size: 3 }),
    ])
    hotRoutes.value = uniqueById((routesRes.data?.data as { list?: Route[] })?.list || [])
    featuredProducts.value = uniqueById((productsRes.data?.data as { list?: Product[] })?.list || [])
    latestBuddies.value = uniqueById((buddiesRes.data?.data as { list?: Buddy[] })?.list || [])
  } catch (err) {
    // 首页数据加载失败不阻断页面展示，但记录原因便于排查
    console.warn('首页数据加载失败:', err)
  } finally {
    loading.value = false
  }
}

function goTo(path: string): void {
  router.push(path)
}

const difficultyColors = {
  easy: '#67c23a',
  medium: '#e6a23c',
  hard: '#f56c6c',
}

onMounted(() => loadData())
</script>

<template>
  <div class="home-page">
    <!-- Hero Banner -->
    <section class="hero-banner">
      <div class="hero-overlay">
        <h1 class="hero-title">山野智行</h1>
        <p class="hero-subtitle">一站式户外出行服务平台</p>
        <div class="hero-search">
          <el-input
            v-model="keyword"
            placeholder="搜索户外路线..."
            size="large"
            clearable
            @keydown="handleKeydown"
            class="search-input"
          >
            <template #append>
              <el-button type="primary" @click="search" :icon="'Search'">搜索</el-button>
            </template>
          </el-input>
        </div>
      </div>
    </section>

    <!-- Hot Routes -->
    <section class="section-block" v-loading="loading">
      <div class="section-header">
        <h2>
          <el-icon><MapLocation /></el-icon> 热门路线
        </h2>
        <el-button link type="primary" @click="goTo('/routes')">查看更多 →</el-button>
      </div>
      <el-row :gutter="20">
        <el-col v-for="route in hotRoutes" :key="route.id" :xs="24" :sm="12" :md="6">
          <el-card
            class="route-card"
            shadow="hover"
            @click="goTo(`/routes/${route.id}`)"
            :body-style="{ padding: '0' }"
          >
            <el-image
              :src="firstImage(route.images || route.cover_image || route.cover)"
              fit="cover"
              class="card-image"
            />
            <div class="card-info">
              <h4>{{ route.title || route.name }}</h4>
              <el-tag
                :type="getDifficultyType(route.difficulty)"
                size="small"
                effect="plain"
              >
                {{ getDifficultyLabel(route.difficulty) }}
              </el-tag>
              <span class="card-meta" v-if="route.distance">
                <el-icon><Location /></el-icon> {{ route.distance }}km
              </span>
              <span class="card-meta" v-if="route.likes_count !== undefined">
                <LikeIcon class="metric-like-icon" /> {{ route.likes_count }}
              </span>
            </div>
          </el-card>
        </el-col>
      </el-row>
      <el-empty v-if="!loading && hotRoutes.length === 0" description="暂无路线" />
    </section>

    <!-- Featured Products -->
    <section class="section-block">
      <div class="section-header">
        <h2>
          <el-icon><ShoppingBag /></el-icon> 精选装备
        </h2>
        <el-button link type="primary" @click="goTo('/products')">查看更多 →</el-button>
      </div>
      <el-row :gutter="20">
        <el-col v-for="product in featuredProducts" :key="product.id" :xs="24" :sm="12" :md="6">
          <el-card class="product-card" shadow="hover" @click="goTo(`/products/${product.id}`)" :body-style="{ padding: '0' }">
            <el-image
              :src="firstImage(product.images || product.image || product.cover)"
              fit="cover"
              class="card-image"
            />
            <div class="card-info">
              <h4>{{ product.name }}</h4>
              <p class="product-price">
                <span class="price-symbol">￥</span>{{ product.price }}
              </p>
              <el-tag v-if="product.category" size="small" effect="plain">{{ getProductCategoryLabel(product.category) }}</el-tag>
            </div>
          </el-card>
        </el-col>
      </el-row>
      <el-empty v-if="featuredProducts.length === 0 && !loading" description="暂无精选装备" />
    </section>

    <!-- Latest Buddies -->
    <section class="section-block">
      <div class="section-header">
        <h2>
          <el-icon><UserFilled /></el-icon> 最新搭子
        </h2>
        <el-button link type="primary" @click="goTo('/buddy')">查看更多 →</el-button>
      </div>
      <el-row :gutter="20">
        <el-col v-for="buddy in latestBuddies" :key="buddy.id" :xs="24" :sm="8">
          <el-card class="buddy-card" shadow="hover" @click="goTo(`/buddy/${buddy.id}`)">
            <div class="buddy-date">
              <el-icon><Calendar /></el-icon>
              {{ buddy.departure_date || buddy.date }}
            </div>
            <h4>{{ buddy.route_name || buddy.custom_route || '自由路线' }}</h4>
            <div class="buddy-meta">
              <el-tag v-if="buddy.fitness_level" size="small" effect="plain">
                {{ getFitnessLevelLabel(buddy.fitness_level) }}
              </el-tag>
              <span class="recruit-count">
                剩余 {{ buddy.recruit_count || 0 }} 人 · 申请 {{ buddy.applicant_count || 0 }} 人
              </span>
            </div>
            <el-tag
              :type="buddy.status === 'recruiting' || buddy.status === '招募中' ? 'success' : 'info'"
              size="small"
              class="status-tag"
            >
              {{ getBuddyStatusLabel(buddy.status) }}
            </el-tag>
          </el-card>
        </el-col>
      </el-row>
      <el-empty v-if="latestBuddies.length === 0 && !loading" description="暂无搭子招募" />
    </section>
  </div>
</template>

<style scoped>
.home-page {
  padding-bottom: 40px;
}

.hero-banner {
  background: linear-gradient(160deg, #0d2818 0%, #1a4d2e 25%, #2d6a3f 50%, #d4924a 85%, #f0c27a 100%);
  border-radius: 16px;
  margin-bottom: 40px;
  overflow: hidden;
  min-height: 320px;
  display: flex;
  align-items: center;
}

.hero-overlay {
  width: 100%;
  padding: 60px 40px;
  text-align: center;
}

.hero-title {
  font-size: 48px;
  font-weight: 800;
  color: #fff;
  margin: 0 0 12px;
  letter-spacing: 8px;
  text-shadow: 0 2px 8px rgba(0, 0, 0, 0.2);
}

.hero-subtitle {
  font-size: 20px;
  color: rgba(255, 255, 255, 0.9);
  margin: 0 0 32px;
  font-weight: 300;
}

.hero-search {
  max-width: 560px;
  margin: 0 auto;
}

.section-block {
  margin-bottom: 40px;
}

.section-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 20px;
}

.section-header h2 {
  font-size: 22px;
  font-weight: 700;
  color: #333;
  display: flex;
  align-items: center;
  gap: 8px;
  margin: 0;
}

.card-image {
  width: 100%;
  height: 180px;
  object-fit: cover;
  border-radius: 8px 8px 0 0;
}

.card-info {
  padding: 14px 16px;
}

.card-info h4 {
  margin: 0 0 8px;
  font-size: 15px;
  font-weight: 600;
  color: #333;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.card-meta {
  font-size: 12px;
  color: #999;
  display: inline-flex;
  align-items: center;
  gap: 2px;
  margin-left: 10px;
}

.metric-like-icon {
  color: #777;
  font-size: 14px;
}

.product-price {
  color: #f56c6c;
  font-size: 20px;
  font-weight: 700;
  margin: 4px 0 8px;
}

.price-symbol {
  font-size: 14px;
}

.route-card,
.product-card {
  cursor: pointer;
  margin-bottom: 20px;
  border-radius: 8px;
  overflow: hidden;
}

.buddy-card {
  cursor: pointer;
  margin-bottom: 20px;
  position: relative;
}

.buddy-date {
  font-size: 16px;
  font-weight: 600;
  color: #1a7a44;
  margin-bottom: 8px;
  display: flex;
  align-items: center;
  gap: 6px;
}

.buddy-meta {
  margin: 10px 0;
  display: flex;
  align-items: center;
  gap: 10px;
}

.recruit-count {
  font-size: 13px;
  color: #666;
}

.status-tag {
  position: absolute;
  top: 14px;
  right: 14px;
}
</style>
