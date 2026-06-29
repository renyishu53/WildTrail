<script setup lang="ts">
import { onMounted, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useAuthStore } from '../stores/auth'
import { getFavorites, updateProfile, uploadAvatar, removeFavorite } from '../api/modules/users'
import { getOrders, deleteOrder } from '../api/modules/orders'
import { getMyBuddies, deleteBuddy, updateBuddy } from '../api/modules/buddy'
import { getMyQA, deleteQA } from '../api/modules/qa'
import { getMyRoutes, toggleRouteStatus } from '../api/modules/routes'
import { getMySecondhand, updateSecondhand, toggleSecondhandStatus } from '../api/modules/secondhand'
import { uploadImage } from '../api/modules/uploads'
import { ElMessage, ElMessageBox, type UploadRequestOptions } from 'element-plus'
import { Plus, User, Delete, Edit } from '@element-plus/icons-vue'
import type { UserInfo } from '../types'
import { getBuddyStatusLabel } from '../utils'

const authStore = useAuthStore()
const router = useRouter()
const route = useRoute()
const activeTab = ref(String(route.query.tab || 'favorites'))
const favorites = ref<Array<Record<string, any>>>([])
const orders = ref<Array<Record<string, any>>>([])
const myBuddies = ref<Array<Record<string, any>>>([])
const myRoutes = ref<Array<Record<string, any>>>([])
const myQA = ref<Array<Record<string, any>>>([])
const mySecondhand = ref<Array<Record<string, any>>>([])
const loading = ref(false)

const editDialogVisible = ref(false)
const submittingEdit = ref(false)
const switchLoading = ref(false)
const uploadingAvatar = ref(false)
const editForm = reactive({
  phone: '',
  contact_info: '',
  avatar: '',
})

const orderStatusMap: Record<string, string> = {
  pending: 'warning',
  paid: 'success',
  cancelled: 'info',
  timeout: 'danger',
}

const orderStatusLabel: Record<string, string> = {
  pending: '待支付',
  paid: '已支付',
  cancelled: '已取消',
  timeout: '已超时',
}

const qaStatusMap: Record<string, string> = {
  pending: 'warning',
  published: 'success',
  rejected: 'danger',
}

const routeStatusMap: Record<string, string> = {
  pending: 'warning',
  published: 'success',
  rejected: 'danger',
  offline: 'info',
}

const routeStatusLabel: Record<string, string> = {
  pending: '待审核',
  published: '已通过',
  rejected: '已驳回',
  offline: '已下线',
}

const qaStatusLabel: Record<string, string> = {
  pending: '待审核',
  published: '已通过',
  rejected: '已驳回',
}

const buddyStatusMap: Record<string, string> = {
  pending: 'warning',
  recruiting: 'success',
  full: 'info',
  completed: 'info',
  cancelled: 'danger',
}

const secondhandEditDialogVisible = ref(false)
const submittingSecondhand = ref(false)
const currentSecondhand = ref<Record<string, any> | null>(null)
const secondhandEditForm = reactive({
  name: '',
  price: 0,
  stock: 1,
  description: '',
  condition: 'good',
  category: 'camping',
  images: '',
})
const secondhandEditImages = ref<string[]>([])
const secondhandUploadingImage = ref(false)

// 搭子编辑
const buddyEditDialogVisible = ref(false)
const submittingBuddyEdit = ref(false)
const currentBuddy = ref<Record<string, any> | null>(null)
const buddyEditForm = reactive({
  custom_route: '',
  departure_date: '',
  fitness_level: 'medium',
  recruit_count: 2,
  description: '',
})
const buddyFitnessOptions = [
  { value: 'beginner', label: '入门' },
  { value: 'medium', label: '中等' },
  { value: 'intense', label: '高强度' },
]

const secondhandStatusMap: Record<string, string> = {
  pending: 'warning',
  listed: 'success',
  rejected: 'danger',
  sold: 'info',
  delisted: 'info',
}

const secondhandStatusLabel: Record<string, string> = {
  pending: '待审核',
  listed: '已上架',
  rejected: '已驳回',
  sold: '已售出',
  delisted: '已下架',
}

const secondhandCategoryOptions = [
  { value: 'clothing', label: '服装' },
  { value: 'protection', label: '防护' },
  { value: 'camping', label: '露营' },
  { value: 'food', label: '食物' },
]

const secondhandConditionOptions = [
  { value: 'like_new', label: '几乎全新' },
  { value: 'good', label: '良好' },
  { value: 'fair', label: '一般' },
  { value: 'worn', label: '有磨损' },
]

function targetTypeLabel(type: string): string {
  const map: Record<string, string> = {
    route: '路线',
    product: '装备',
    secondhand: '二手',
    qa: '问答',
    buddy: '搭子',
  }
  return map[type] || type || '未知'
}

async function loadTabData() {
  loading.value = true
  try {
    if (activeTab.value === 'favorites') {
      const res = await getFavorites()
      favorites.value = res.data?.data || []
    } else if (activeTab.value === 'orders') {
      const res = await getOrders()
      orders.value = res.data?.data?.list || []
    } else if (activeTab.value === 'buddies') {
      const res = await getMyBuddies()
      myBuddies.value = res.data?.data?.posts || []
    } else if (activeTab.value === 'routes') {
      const res = await getMyRoutes()
      myRoutes.value = res.data?.data || []
    } else if (activeTab.value === 'qa') {
      const res = await getMyQA()
      myQA.value = res.data?.data || []
    } else if (activeTab.value === 'secondhand') {
      const res = await getMySecondhand({})
      const data = res.data?.data as any
      mySecondhand.value = Array.isArray(data) ? data : (data?.list || [])
    }
  } catch (e: any) {
    ElMessage.error(e.response?.data?.msg || e.message || '加载数据失败')
  } finally {
    loading.value = false
  }
}

function handleTabChange(name: string) {
  activeTab.value = name
  loadTabData()
}

function goToQA(row: Record<string, any>) {
  if (row.status === 'published') {
    router.push(`/qa/${row.id}`)
    return
  }
  ElMessage.info('内容通过审核后可查看详情')
}

function editQA(row: Record<string, any>) {
  router.push(`/qa/${row.id}/edit`)
}

function goToBuddy(row: Record<string, any>) {
  router.push(`/buddy/${row.id}`)
}

function editBuddy(row: Record<string, any>) {
  currentBuddy.value = row
  buddyEditForm.custom_route = row.custom_route || ''
  buddyEditForm.departure_date = row.departure_date || ''
  buddyEditForm.fitness_level = row.fitness_level || 'medium'
  buddyEditForm.recruit_count = row.recruit_count || 2
  buddyEditForm.description = row.description || ''
  buddyEditDialogVisible.value = true
}

async function handleBuddyEditSubmit() {
  if (!currentBuddy.value) return
  submittingBuddyEdit.value = true
  try {
    await updateBuddy(currentBuddy.value.id, {
      custom_route: buddyEditForm.custom_route,
      departure_date: buddyEditForm.departure_date,
      fitness_level: buddyEditForm.fitness_level,
      recruit_count: buddyEditForm.recruit_count,
      description: buddyEditForm.description,
    })
    buddyEditDialogVisible.value = false
    ElMessage.success('编辑成功，等待管理员审核')
    loadTabData()
  } catch (e: any) {
    ElMessage.error(e.response?.data?.msg || e.message || '编辑失败')
  } finally {
    submittingBuddyEdit.value = false
  }
}

function goToRoute(row: Record<string, any>) {
  if (row.status === 'published') {
    router.push(`/routes/${row.id}`)
    return
  }
  ElMessage.info('路线通过审核后可查看详情')
}

function editRoute(row: Record<string, any>) {
  router.push(`/routes/${row.id}/edit`)
}

function targetPathFor(type: string, id: number | string): string {
  const map: Record<string, string> = {
    route: `/routes/${id}`,
    product: `/products/${id}`,
    secondhand: `/secondhand/${id}`,
    qa: `/qa/${id}`,
    buddy: `/buddy/${id}`,
  }
  return map[type] || ''
}

function goToFavorite(row: Record<string, any>) {
  const targetType = String(row.target_type || '')
  const targetId = row.target_id || row.target_info?.id
  const path = targetId ? targetPathFor(targetType, targetId) : ''
  if (!path) return
  router.push(path)
}

function goToOrder(row: Record<string, any>) {
  router.push(row.id ? `/orders?highlight=${row.id}` : '/orders')
}

function goToSecondhand(row: Record<string, any>) {
  if (row.status === 'listed' || row.status === 'sold') {
    router.push(`/secondhand/${row.id}`)
    return
  }
  openSecondhandEdit(row)
}

async function handleDeleteBuddy(row: Record<string, any>) {
  try {
    await ElMessageBox.confirm(`确定删除搭子「${row.custom_route || row.route_name || '自由路线'}」吗？`, '确认删除', { type: 'warning' })
  } catch { return }
  try {
    await deleteBuddy(row.id)
    ElMessage.success('已删除')
    loadTabData()
  } catch (e: any) {
    ElMessage.error(e.response?.data?.msg || e.message || '删除失败')
  }
}

async function handleDeleteQA(row: Record<string, any>) {
  try {
    await ElMessageBox.confirm(`确定删除问答「${row.title}」吗？`, '确认删除', { type: 'warning' })
  } catch { return }
  try {
    await deleteQA(row.id)
    ElMessage.success('已删除')
    loadTabData()
  } catch (e: any) {
    ElMessage.error(e.response?.data?.msg || e.message || '删除失败')
  }
}

async function handleToggleRoute(row: Record<string, any>) {
  const isOffline = row.status === 'offline'
  const action = isOffline ? '上线' : '下线'
  const msg = isOffline
    ? '重新上线需要管理员审核，确定继续？'
    : '确定下线该路线？'
  try {
    await ElMessageBox.confirm(msg, `确认${action}`, { type: 'warning' })
  } catch { return }
  try {
    const newStatus = isOffline ? 'published' : 'offline'
    await toggleRouteStatus(row.id, newStatus)
    ElMessage.success(isOffline ? '已提交上线申请，等待审核' : '已下线')
    loadTabData()
  } catch (e: any) {
    ElMessage.error(e.response?.data?.msg || e.message || '操作失败')
  }
}

async function handleToggleSecondhand(row: Record<string, any>) {
  const isDelisted = row.status === 'delisted'
  const action = isDelisted ? '上架' : '下架'
  const msg = isDelisted
    ? '重新上架需要管理员审核，确定继续？'
    : '确定下架该商品？'
  try {
    await ElMessageBox.confirm(msg, `确认${action}`, { type: 'warning' })
  } catch { return }
  try {
    const newStatus = isDelisted ? 'listed' : 'delisted'
    await toggleSecondhandStatus(row.id, newStatus)
    ElMessage.success(isDelisted ? '已提交上架申请，等待审核' : '已下架')
    loadTabData()
  } catch (e: any) {
    ElMessage.error(e.response?.data?.msg || e.message || '操作失败')
  }
}

async function handleRemoveFavorite(row: Record<string, any>) {
  try {
    await removeFavorite(row.id)
    ElMessage.success('已取消收藏')
    loadTabData()
  } catch (e: any) {
    ElMessage.error(e.response?.data?.msg || e.message || '取消失败')
  }
}

async function handleDeleteOrder(row: Record<string, any>) {
  try {
    await ElMessageBox.confirm('确定删除该订单记录吗？', '确认删除', { type: 'warning' })
  } catch { return }
  try {
    await deleteOrder(row.id)
    ElMessage.success('已删除')
    loadTabData()
  } catch (e: any) {
    ElMessage.error(e.response?.data?.msg || e.message || '删除失败')
  }
}

function openEditDialog() {
  const user = (authStore.user || {}) as Partial<UserInfo> & { contact?: string; contact_info?: string }
  editForm.phone = user.phone || ''
  editForm.contact_info = (user as any).contact || (user as any).contact_info || ''
  editForm.avatar = user.avatar || ''
  editDialogVisible.value = true
}

async function handleAvatarUpload(options: UploadRequestOptions) {
  uploadingAvatar.value = true
  try {
    const res = await uploadAvatar(options.file as File)
    editForm.avatar = res.data.data.avatar
    await authStore.restoreSession()
    ElMessage.success('头像已上传')
    options.onSuccess?.(res.data)
  } catch (e: any) {
    ElMessage.error(e.response?.data?.msg || e.message || '头像上传失败')
    options.onError?.(e)
  } finally {
    uploadingAvatar.value = false
  }
}

async function handleEditSubmit() {
  submittingEdit.value = true
  try {
    await updateProfile({
      avatar: editForm.avatar,
      contact_info: editForm.contact_info,
      contact: editForm.contact_info,
    })
    await authStore.restoreSession()
    editDialogVisible.value = false
    ElMessage.success('资料已更新')
  } catch (e: any) {
    ElMessage.error(e.response?.data?.msg || e.message || '更新失败')
  } finally {
    submittingEdit.value = false
  }
}

function openSecondhandEdit(row: Record<string, any>) {
  currentSecondhand.value = row
  secondhandEditForm.name = row.name || ''
  secondhandEditForm.price = row.price || 0
  secondhandEditForm.stock = row.stock || 1
  secondhandEditForm.description = row.description || ''
  secondhandEditForm.condition = row.condition || 'good'
  secondhandEditForm.category = row.category || 'camping'
  secondhandEditForm.images = row.images || ''
  secondhandEditImages.value = parseImages(row.images || '')
  secondhandEditDialogVisible.value = true
}

async function handleSecondhandEditSubmit() {
  if (!currentSecondhand.value) return
  submittingSecondhand.value = true
  try {
    await updateSecondhand(currentSecondhand.value.id, {
      name: secondhandEditForm.name,
      price: secondhandEditForm.price,
      stock: secondhandEditForm.stock,
      description: secondhandEditForm.description,
      condition: secondhandEditForm.condition,
      category: secondhandEditForm.category,
      images: parseImages(secondhandEditForm.images),
    })
    secondhandEditDialogVisible.value = false
    ElMessage.success('编辑成功，等待管理员审核')
    loadTabData()
  } catch (e: any) {
    ElMessage.error(e.response?.data?.msg || e.message || '编辑失败')
  } finally {
    submittingSecondhand.value = false
  }
}

function parseImages(images: any): string[] {
  if (!images) return []
  if (Array.isArray(images)) return images
  if (typeof images === 'string') return images.split(',').map((item) => item.trim()).filter(Boolean)
  return []
}

async function handleSecondhandImageUpload(options: UploadRequestOptions) {
  secondhandUploadingImage.value = true
  try {
    const res = await uploadImage(options.file as File, 'secondhand')
    const url = res.data?.data?.url || ''
    if (url) {
      secondhandEditImages.value = [...secondhandEditImages.value, url].slice(0, 3)
      secondhandEditForm.images = secondhandEditImages.value.join(',')
      ElMessage.success('图片上传成功')
    }
  } catch {
    ElMessage.error('图片上传失败')
  } finally {
    secondhandUploadingImage.value = false
  }
}

function handleSecondhandImageRemove(url: string) {
  secondhandEditImages.value = secondhandEditImages.value.filter((item) => item !== url)
  secondhandEditForm.images = secondhandEditImages.value.join(',')
}

async function handleSwitchIdentity() {
  const currentIsSenior = authStore.user?.identity === 'senior'
  const targetIdentity = currentIsSenior ? 'beginner' : 'senior'
  const targetLabel = currentIsSenior ? '新手' : '资深'
  try {
    await ElMessageBox.confirm(`确定切换为${targetLabel}身份吗？`, '切换身份', {
      confirmButtonText: '确定',
      cancelButtonText: '取消',
      type: 'warning',
    })
    switchLoading.value = true
    await authStore.switchIdentity(targetIdentity)
    ElMessage.success('身份已切换')
  } catch (e: any) {
    if (e !== 'cancel') ElMessage.error(e.response?.data?.msg || e.message || '切换失败')
  } finally {
    switchLoading.value = false
  }
}

onMounted(loadTabData)

watch(
  () => route.query.tab,
  (tab) => {
    const nextTab = String(tab || 'favorites')
    if (nextTab && nextTab !== activeTab.value) {
      activeTab.value = nextTab
      loadTabData()
    }
  },
)
</script>

<template>
  <div class="profile-page">
    <el-row :gutter="24">
      <el-col :md="7" :sm="24">
        <el-card class="sidebar-card" shadow="never">
          <div class="avatar-section">
            <el-avatar :size="82" :src="authStore.user?.avatar">
              <el-icon :size="40"><User /></el-icon>
            </el-avatar>
            <h3 class="username">{{ authStore.user?.username || '用户' }}</h3>
            <div class="user-tags">
              <el-tag v-if="authStore.user?.role === 'admin'" type="danger" size="small" effect="dark">管理员</el-tag>
              <el-tag :type="authStore.user?.identity === 'senior' ? 'warning' : 'success'" size="small" effect="plain">
                {{ authStore.user?.identity === 'senior' ? '资深' : '新手' }}
              </el-tag>
            </div>
          </div>
          <div class="sidebar-actions">
            <el-button
              :type="authStore.user?.identity === 'senior' ? '' : 'warning'"
              :loading="switchLoading"
              @click="handleSwitchIdentity"
              class="full-button"
            >
              {{ authStore.user?.identity === 'senior' ? '切换为新手' : '切换为资深' }}
            </el-button>
            <el-button class="full-button edit-button" @click="openEditDialog">编辑资料</el-button>
          </div>
        </el-card>
      </el-col>

      <el-col :md="17" :sm="24">
        <el-card shadow="never">
          <el-tabs v-model="activeTab" @tab-change="handleTabChange">
            <el-tab-pane label="我的收藏" name="favorites">
              <div v-loading="loading">
                <el-table v-if="favorites.length" :data="favorites" style="width: 100%">
                  <el-table-column label="类型" width="90">
                    <template #default="{ row }">
                      <el-tag size="small" type="info">{{ targetTypeLabel(row.target_type) }}</el-tag>
                    </template>
                  </el-table-column>
                  <el-table-column label="名称">
                    <template #default="{ row }">
                      <el-button link type="primary" @click="goToFavorite(row)">
                        {{ row.target_info?.title || row.target_info?.name || row.title || row.name || '-' }}
                      </el-button>
                    </template>
                  </el-table-column>
                  <el-table-column label="时间" prop="created_at" width="170" />
                  <el-table-column label="操作" width="100">
                    <template #default="{ row }">
                      <el-button link type="danger" @click.stop="handleRemoveFavorite(row)">取消收藏</el-button>
                    </template>
                  </el-table-column>
                </el-table>
                <el-empty v-if="!loading && favorites.length === 0" description="暂无收藏" />
              </div>
            </el-tab-pane>

            <el-tab-pane label="我的订单" name="orders">
              <div v-loading="loading">
                <el-table v-if="orders.length" :data="orders" style="width: 100%">
                  <el-table-column label="订单号" width="190">
                    <template #default="{ row }">
                      <el-button link type="primary" @click="goToOrder(row)">{{ row.order_no || row.id || '-' }}</el-button>
                    </template>
                  </el-table-column>
                  <el-table-column label="金额" width="120">
                    <template #default="{ row }">
                      <span class="order-amount">￥{{ row.total_amount || row.amount || 0 }}</span>
                    </template>
                  </el-table-column>
                  <el-table-column label="状态" width="100">
                    <template #default="{ row }">
                      <el-tag :type="orderStatusMap[row.status] || 'info'" size="small">
                        {{ orderStatusLabel[row.status] || row.status }}
                      </el-tag>
                    </template>
                  </el-table-column>
                  <el-table-column label="时间" prop="created_at" width="170" />
                  <el-table-column label="操作" width="80">
                    <template #default="{ row }">
                      <el-button link type="danger" @click.stop="handleDeleteOrder(row)">删除</el-button>
                    </template>
                  </el-table-column>
                </el-table>
                <el-empty v-if="!loading && orders.length === 0" description="暂无订单" />
              </div>
            </el-tab-pane>

            <el-tab-pane label="我的搭子" name="buddies">
              <div v-loading="loading">
                <el-table v-if="myBuddies.length" :data="myBuddies" style="width: 100%">
                  <el-table-column label="路线">
                    <template #default="{ row }">
                      <el-button link type="primary" @click="goToBuddy(row)">
                        {{ row.route_name || row.custom_route || '自由路线' }}
                      </el-button>
                    </template>
                  </el-table-column>
                  <el-table-column label="出发日期" prop="departure_date" width="130" />
                  <el-table-column label="申请人数" width="100">
                    <template #default="{ row }">{{ row.applicant_count || 0 }}</template>
                  </el-table-column>
                  <el-table-column label="待审核" width="100">
                    <template #default="{ row }">
                      <el-tag :type="row.pending_count > 0 ? 'warning' : 'info'" size="small">
                        {{ row.pending_count || 0 }}
                      </el-tag>
                    </template>
                  </el-table-column>
                  <el-table-column label="状态" width="100">
                    <template #default="{ row }">
                      <el-tag :type="buddyStatusMap[row.status] || 'info'" size="small">
                        {{ getBuddyStatusLabel(row.status) }}
                      </el-tag>
                    </template>
                  </el-table-column>
                  <el-table-column label="操作" width="140">
                    <template #default="{ row }">
                      <el-button link type="primary" @click="editBuddy(row)">编辑</el-button>
                      <el-button link type="danger" @click.stop="handleDeleteBuddy(row)">删除</el-button>
                    </template>
                  </el-table-column>
                </el-table>
                <el-empty v-if="!loading && myBuddies.length === 0" description="暂无搭子发布" />
              </div>
            </el-tab-pane>

            <el-tab-pane label="我的路线" name="routes">
              <div v-loading="loading">
                <el-table v-if="myRoutes.length" :data="myRoutes" style="width: 100%">
                  <el-table-column label="路线名称">
                    <template #default="{ row }">
                      <el-button link type="primary" @click="goToRoute(row)">{{ row.title || '-' }}</el-button>
                    </template>
                  </el-table-column>
                  <el-table-column label="地区" prop="region" width="110" />
                  <el-table-column label="距离" width="90">
                    <template #default="{ row }">{{ row.distance || 0 }} km</template>
                  </el-table-column>
                  <el-table-column label="审核状态" width="110">
                    <template #default="{ row }">
                      <el-tag :type="routeStatusMap[row.status] || 'info'" size="small">
                        {{ routeStatusLabel[row.status] || row.status || '未知' }}
                      </el-tag>
                    </template>
                  </el-table-column>
                  <el-table-column label="时间" prop="created_at" width="170" />
                  <el-table-column label="操作" width="200">
                    <template #default="{ row }">
                      <el-button link type="primary" @click="goToRoute(row)">查看</el-button>
                      <el-button link type="primary" @click="editRoute(row)">编辑</el-button>
                      <el-button
                        v-if="row.status === 'published'"
                        link
                        type="warning"
                        @click.stop="handleToggleRoute(row)"
                      >下线</el-button>
                      <el-button
                        v-if="row.status === 'offline'"
                        link
                        type="success"
                        @click.stop="handleToggleRoute(row)"
                      >上线</el-button>
                    </template>
                  </el-table-column>
                </el-table>
                <el-empty v-if="!loading && myRoutes.length === 0" description="暂无路线发布" />
              </div>
            </el-tab-pane>

            <el-tab-pane label="我的问答" name="qa">
              <div v-loading="loading">
                <el-table v-if="myQA.length" :data="myQA" style="width: 100%">
                  <el-table-column label="类型" width="100">
                    <template #default="{ row }">
                      <el-tag :type="row.type === 'experience' ? 'success' : 'warning'" size="small">
                        {{ row.type_label || (row.type === 'experience' ? '经验分享' : '提问求助') }}
                      </el-tag>
                    </template>
                  </el-table-column>
                  <el-table-column label="标题">
                    <template #default="{ row }">
                      <el-button link type="primary" @click="goToQA(row)">{{ row.title || '-' }}</el-button>
                    </template>
                  </el-table-column>
                  <el-table-column label="审核状态" width="110">
                    <template #default="{ row }">
                      <el-tag :type="qaStatusMap[row.status] || 'info'" size="small">
                        {{ qaStatusLabel[row.status] || row.status || '未知' }}
                      </el-tag>
                    </template>
                  </el-table-column>
                  <el-table-column label="时间" prop="created_at" width="170" />
                  <el-table-column label="操作" width="200">
                    <template #default="{ row }">
                      <el-button link type="primary" @click="goToQA(row)">查看</el-button>
                      <el-button link type="primary" @click="editQA(row)">编辑</el-button>
                      <el-button link type="danger" @click.stop="handleDeleteQA(row)">删除</el-button>
                    </template>
                  </el-table-column>
                </el-table>
                <el-empty v-if="!loading && myQA.length === 0" description="暂无问答" />
              </div>
            </el-tab-pane>

            <el-tab-pane label="我的二手" name="secondhand">
              <div v-loading="loading">
                <el-table v-if="mySecondhand.length" :data="mySecondhand" style="width: 100%">
                  <el-table-column label="商品名称">
                    <template #default="{ row }">
                      <el-button link type="primary" @click="goToSecondhand(row)">{{ row.name || '-' }}</el-button>
                    </template>
                  </el-table-column>
                  <el-table-column label="分类" width="90">
                    <template #default="{ row }">
                      <el-tag size="small" type="info">
                        {{ secondhandCategoryOptions.find(c => c.value === row.category)?.label || row.category }}
                      </el-tag>
                    </template>
                  </el-table-column>
                  <el-table-column label="价格" width="100">
                    <template #default="{ row }">
                      <span class="order-amount">￥{{ row.price }}</span>
                    </template>
                  </el-table-column>
                  <el-table-column label="审核状态" width="100">
                    <template #default="{ row }">
                      <el-tag :type="secondhandStatusMap[row.status] || 'info'" size="small">
                        {{ secondhandStatusLabel[row.status] || row.status || '未知' }}
                      </el-tag>
                    </template>
                  </el-table-column>
                  <el-table-column label="时间" prop="created_at" width="170" />
                  <el-table-column label="操作" width="180">
                    <template #default="{ row }">
                      <el-button link type="primary" @click="openSecondhandEdit(row)">编辑</el-button>
                      <el-button
                        v-if="row.status === 'listed'"
                        link
                        type="warning"
                        @click.stop="handleToggleSecondhand(row)"
                      >下架</el-button>
                      <el-button
                        v-if="row.status === 'delisted'"
                        link
                        type="success"
                        @click.stop="handleToggleSecondhand(row)"
                      >上架</el-button>
                    </template>
                  </el-table-column>
                </el-table>
                <el-empty v-if="!loading && mySecondhand.length === 0" description="暂无二手商品" />
              </div>
            </el-tab-pane>
          </el-tabs>
        </el-card>
      </el-col>
    </el-row>

    <el-dialog v-model="editDialogVisible" title="编辑资料" width="440px">
      <el-form :model="editForm" label-position="top">
        <el-form-item label="头像">
          <div class="avatar-upload-row">
            <el-avatar :size="64" :src="editForm.avatar || authStore.user?.avatar">
              <el-icon><User /></el-icon>
            </el-avatar>
            <el-upload
              :http-request="handleAvatarUpload"
              :show-file-list="false"
              accept=".jpg,.jpeg,.png,.webp"
            >
              <el-button :loading="uploadingAvatar">上传图片</el-button>
            </el-upload>
          </div>
        </el-form-item>
        <el-form-item label="联系方式">
          <el-input
            v-model="editForm.contact_info"
            type="textarea"
            :rows="3"
            placeholder="例如微信号、QQ 或其他联系说明"
          />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="editDialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="submittingEdit" @click="handleEditSubmit">保存</el-button>
      </template>
    </el-dialog>

    <!-- 编辑二手商品对话框 -->
    <el-dialog v-model="secondhandEditDialogVisible" title="编辑二手商品" width="500px">
      <el-form :model="secondhandEditForm" label-position="top">
        <el-form-item label="商品名称">
          <el-input v-model="secondhandEditForm.name" placeholder="请输入商品名称" />
        </el-form-item>
        <el-form-item label="分类">
          <el-select v-model="secondhandEditForm.category" style="width: 100%">
            <el-option v-for="opt in secondhandCategoryOptions" :key="opt.value" :label="opt.label" :value="opt.value" />
          </el-select>
        </el-form-item>
        <el-form-item label="价格">
          <el-input-number v-model="secondhandEditForm.price" :min="0" :precision="2" style="width: 100%" />
        </el-form-item>
        <el-form-item label="库存">
          <el-input-number v-model="secondhandEditForm.stock" :min="1" :max="999" style="width: 100%" />
        </el-form-item>
        <el-form-item label="成色">
          <el-select v-model="secondhandEditForm.condition" style="width: 100%">
            <el-option v-for="opt in secondhandConditionOptions" :key="opt.value" :label="opt.label" :value="opt.value" />
          </el-select>
        </el-form-item>
        <el-form-item label="图片">
          <div class="edit-images-preview">
            <div v-for="(url, idx) in secondhandEditImages" :key="idx" class="edit-image-wrapper">
              <el-image
                :src="url"
                :preview-src-list="secondhandEditImages"
                fit="cover"
                class="edit-image-item"
              />
              <el-button
                class="edit-image-delete"
                type="danger"
                circle
                size="small"
                :icon="Delete"
                @click="handleSecondhandImageRemove(url)"
              />
            </div>
          </div>
          <el-upload
            list-type="picture-card"
            :limit="3"
            :http-request="handleSecondhandImageUpload"
            :on-remove="handleSecondhandImageRemove"
            :disabled="secondhandUploadingImage"
            accept=".jpg,.jpeg,.png,.webp"
          >
            <el-icon><Plus /></el-icon>
          </el-upload>
        </el-form-item>
        <el-form-item label="描述">
          <el-input v-model="secondhandEditForm.description" type="textarea" :rows="3" placeholder="请输入商品描述" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="secondhandEditDialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="submittingSecondhand" @click="handleSecondhandEditSubmit">
          保存并提交审核
        </el-button>
      </template>
    </el-dialog>

    <!-- 编辑搭子对话框 -->
    <el-dialog v-model="buddyEditDialogVisible" title="编辑搭子招募" width="500px">
      <el-form :model="buddyEditForm" label-position="top">
        <el-form-item label="路线名称">
          <el-input v-model="buddyEditForm.custom_route" placeholder="请输入路线名称" />
        </el-form-item>
        <el-form-item label="出发日期">
          <el-date-picker
            v-model="buddyEditForm.departure_date"
            type="date"
            placeholder="选择出发日期"
            style="width: 100%"
            value-format="YYYY-MM-DD"
          />
        </el-form-item>
        <el-form-item label="体能要求">
          <el-select v-model="buddyEditForm.fitness_level" style="width: 100%">
            <el-option v-for="opt in buddyFitnessOptions" :key="opt.value" :label="opt.label" :value="opt.value" />
          </el-select>
        </el-form-item>
        <el-form-item label="招募人数">
          <el-input-number v-model="buddyEditForm.recruit_count" :min="1" :max="99" style="width: 100%" />
        </el-form-item>
        <el-form-item label="描述">
          <el-input v-model="buddyEditForm.description" type="textarea" :rows="3" placeholder="请描述招募要求和行程安排" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="buddyEditDialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="submittingBuddyEdit" @click="handleBuddyEditSubmit">
          保存并提交审核
        </el-button>
      </template>
    </el-dialog>
  </div>
</template>

<style scoped>
.profile-page {
  padding-bottom: 40px;
}

.sidebar-card {
  border-radius: 8px;
  margin-bottom: 20px;
}

.avatar-section {
  text-align: center;
  padding: 20px 0;
}

.username {
  margin: 12px 0 8px;
  font-size: 20px;
  color: #333;
}

.user-tags {
  display: flex;
  gap: 6px;
  justify-content: center;
}

.sidebar-actions {
  padding-top: 20px;
  border-top: 1px solid #f0f0f0;
}

.full-button {
  width: 100%;
}

.edit-button {
  margin-top: 8px;
  margin-left: 0;
}

.order-amount {
  color: #f56c6c;
  font-weight: 600;
}

.avatar-upload-row {
  display: flex;
  align-items: center;
  gap: 16px;
}

.edit-images-preview {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-bottom: 8px;
}

.edit-image-wrapper {
  position: relative;
  display: inline-flex;
}

.edit-image-item {
  width: 80px;
  height: 80px;
  border-radius: 6px;
  border: 1px solid #e0e0e0;
}

.edit-image-delete {
  position: absolute;
  top: -8px;
  right: -8px;
  padding: 2px;
  width: 20px;
  height: 20px;
  min-height: unset;
  font-size: 10px;
}
</style>
