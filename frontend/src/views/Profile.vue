<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import { useAuthStore } from '../stores/auth'
import { getFavorites, updateProfile, uploadAvatar } from '../api/modules/users'
import { getOrders } from '../api/modules/orders'
import { getMyBuddies } from '../api/modules/buddy'
import { getMyQA } from '../api/modules/qa'
import { ElMessage, ElMessageBox, type UploadRequestOptions } from 'element-plus'

const authStore = useAuthStore()
const activeTab = ref('favorites')
const favorites = ref<Array<Record<string, any>>>([])
const orders = ref<Array<Record<string, any>>>([])
const myBuddies = ref<Array<Record<string, any>>>([])
const myQA = ref<Array<Record<string, any>>>([])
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
    } else if (activeTab.value === 'qa') {
      const res = await getMyQA()
      myQA.value = res.data?.data || []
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

function openEditDialog() {
  const user = authStore.user || {}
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
                      {{ row.target_info?.title || row.target_info?.name || row.title || row.name || '-' }}
                    </template>
                  </el-table-column>
                  <el-table-column label="时间" prop="created_at" width="170" />
                </el-table>
                <el-empty v-if="!loading && favorites.length === 0" description="暂无收藏" />
              </div>
            </el-tab-pane>

            <el-tab-pane label="我的订单" name="orders">
              <div v-loading="loading">
                <el-table v-if="orders.length" :data="orders" style="width: 100%">
                  <el-table-column label="订单号" width="190">
                    <template #default="{ row }">{{ row.order_no || row.id || '-' }}</template>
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
                </el-table>
                <el-empty v-if="!loading && orders.length === 0" description="暂无订单" />
              </div>
            </el-tab-pane>

            <el-tab-pane label="我的搭子" name="buddies">
              <div v-loading="loading">
                <el-table v-if="myBuddies.length" :data="myBuddies" style="width: 100%">
                  <el-table-column label="路线">
                    <template #default="{ row }">{{ row.route_name || row.custom_route || '自由路线' }}</template>
                  </el-table-column>
                  <el-table-column label="出发日期" prop="departure_date" width="130" />
                  <el-table-column label="状态" width="100">
                    <template #default="{ row }">
                      <el-tag :type="row.status === 'recruiting' ? 'success' : 'info'" size="small">
                        {{ row.status === 'recruiting' ? '招募中' : row.status }}
                      </el-tag>
                    </template>
                  </el-table-column>
                </el-table>
                <el-empty v-if="!loading && myBuddies.length === 0" description="暂无搭子发布" />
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
                  <el-table-column label="标题" prop="title" />
                  <el-table-column label="时间" prop="created_at" width="170" />
                </el-table>
                <el-empty v-if="!loading && myQA.length === 0" description="暂无问答" />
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
</style>
