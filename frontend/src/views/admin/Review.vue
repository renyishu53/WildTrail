<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { getPendingRoutes, reviewRoute, getPendingSecondhand, reviewSecondhand, getPendingQA, reviewQA, getPendingBuddies, reviewBuddy } from '../../api/modules/admin'
import { ElMessage } from 'element-plus'

const activeTab = ref<string>('routes')

// Route review data
const routeList = ref<Array<Record<string, unknown>>>([])
const routeLoading = ref<boolean>(false)

// Secondhand review data
const secondhandList = ref<Array<Record<string, unknown>>>([])
const secondhandLoading = ref<boolean>(false)

// QA review data
const qaList = ref<Array<Record<string, unknown>>>([])
const qaLoading = ref<boolean>(false)

// Buddy review data
const buddyList = ref<Array<Record<string, unknown>>>([])
const buddyLoading = ref<boolean>(false)

// Reject dialog
const rejectDialogVisible = ref<boolean>(false)
const rejectReason = ref<string>('')
const rejectTarget = ref<{ type: string; id: number | string } | null>(null)

async function loadRoutes() {
  routeLoading.value = true
  try {
    const res = await getPendingRoutes()
    routeList.value = res.data?.data?.list || []
  } catch (e) {
    routeList.value = []
  } finally {
    routeLoading.value = false
  }
}

async function loadSecondhand() {
  secondhandLoading.value = true
  try {
    const res = await getPendingSecondhand()
    secondhandList.value = res.data?.data?.list || []
  } catch (e) {
    secondhandList.value = []
  } finally {
    secondhandLoading.value = false
  }
}

async function loadQA() {
  qaLoading.value = true
  try {
    const res = await getPendingQA()
    qaList.value = res.data?.data?.list || []
  } catch (e) {
    qaList.value = []
  } finally {
    qaLoading.value = false
  }
}

async function loadBuddies() {
  buddyLoading.value = true
  try {
    const res = await getPendingBuddies()
    buddyList.value = res.data?.data?.list || []
  } catch (e) {
    buddyList.value = []
  } finally {
    buddyLoading.value = false
  }
}

function handleTabChange(tab: string) {
  activeTab.value = tab
  if (tab === 'routes') loadRoutes()
  else if (tab === 'secondhand') loadSecondhand()
  else if (tab === 'qa') loadQA()
  else if (tab === 'buddies') loadBuddies()
}

async function handleApprove(type: string, id: number | string) {
  try {
    if (type === 'routes') await reviewRoute(id, 'approve')
    else if (type === 'secondhand') await reviewSecondhand(id, 'approve')
    else if (type === 'qa') await reviewQA(id, 'approve')
    else await reviewBuddy(id, 'approve')
    ElMessage.success('已通过')
    handleTabChange(activeTab.value)
  } catch (e) {
    ElMessage.error(e.response?.data?.msg || e.message || '操作失败')
  }
}

function openRejectDialog(type, id) {
  rejectTarget.value = { type, id }
  rejectReason.value = ''
  rejectDialogVisible.value = true
}

async function handleReject() {
  if (!rejectReason.value.trim()) {
    ElMessage.warning('请填写驳回理由')
    return
  }
  try {
    const { type, id } = rejectTarget.value
    if (type === 'routes') await reviewRoute(id, 'reject', rejectReason.value)
    else if (type === 'secondhand') await reviewSecondhand(id, 'reject', rejectReason.value)
    else if (type === 'qa') await reviewQA(id, 'reject', rejectReason.value)
    else await reviewBuddy(id, 'reject', rejectReason.value)
    ElMessage.success('已驳回')
    rejectDialogVisible.value = false
    handleTabChange(activeTab.value)
  } catch (e) {
    ElMessage.error(e.response?.data?.msg || e.message || '操作失败')
  }
}

onMounted(() => loadRoutes())
</script>

<template>
  <div class="admin-review">
    <h1 class="page-title">内容审核</h1>

    <el-card shadow="never">
      <el-tabs v-model="activeTab" @tab-change="handleTabChange">
        <!-- Route Review -->
        <el-tab-pane label="待审核路线" name="routes">
          <el-table :data="routeList" v-loading="routeLoading" style="width: 100%">
            <el-table-column label="标题" prop="title" min-width="150" />
            <el-table-column label="分类" width="100">
              <template #default="{ row }">
                <el-tag size="small" effect="plain">{{ row.category }}</el-tag>
              </template>
            </el-table-column>
            <el-table-column label="难度" width="80">
              <template #default="{ row }">
                <el-tag size="small" type="info" effect="plain">{{ row.difficulty }}</el-tag>
              </template>
            </el-table-column>
            <el-table-column label="发布者" width="100">
              <template #default="{ row }">
                {{ row.username || row.user?.username || '-' }}
              </template>
            </el-table-column>
            <el-table-column label="时间" prop="created_at" width="160" />
            <el-table-column label="操作" width="180">
              <template #default="{ row }">
                <el-button size="small" type="success" @click="handleApprove('routes', row.id)">通过</el-button>
                <el-button size="small" type="danger" @click="openRejectDialog('routes', row.id)">驳回</el-button>
              </template>
            </el-table-column>
          </el-table>
          <el-empty v-if="!routeLoading && routeList.length === 0" description="暂无待审核路线" />
        </el-tab-pane>

        <!-- Secondhand Review -->
        <el-tab-pane label="待审核二手" name="secondhand">
          <el-table :data="secondhandList" v-loading="secondhandLoading" style="width: 100%">
            <el-table-column label="名称" prop="name" min-width="150" />
            <el-table-column label="成色" width="90">
              <template #default="{ row }">
                <el-tag size="small" effect="plain">{{ row.condition }}</el-tag>
              </template>
            </el-table-column>
            <el-table-column label="价格" width="90">
              <template #default="{ row }">
                <span style="color: #f56c6c">￥{{ row.price }}</span>
              </template>
            </el-table-column>
            <el-table-column label="图片" width="100">
              <template #default="{ row }">
                <el-image
                  v-if="row.images && row.images[0]"
                  :src="row.images[0]"
                  fit="cover"
                  style="width: 60px; height: 60px; border-radius: 4px"
                />
                <span v-else>-</span>
              </template>
            </el-table-column>
            <el-table-column label="卖家" width="100">
              <template #default="{ row }">
                {{ row.seller_name || row.seller_id || '-' }}
              </template>
            </el-table-column>
            <el-table-column label="操作" width="180">
              <template #default="{ row }">
                <el-button size="small" type="success" @click="handleApprove('secondhand', row.id)">通过</el-button>
                <el-button size="small" type="danger" @click="openRejectDialog('secondhand', row.id)">驳回</el-button>
              </template>
            </el-table-column>
          </el-table>
          <el-empty v-if="!secondhandLoading && secondhandList.length === 0" description="暂无待审核二手" />
        </el-tab-pane>

        <!-- QA Review -->
        <el-tab-pane label="待审核问答" name="qa">
          <el-table :data="qaList" v-loading="qaLoading" style="width: 100%">
            <el-table-column label="类型" width="80">
              <template #default="{ row }">
                <el-tag :type="row.type === '经验' ? 'success' : ''" size="small">
                  {{ row.type === '经验' ? '经验' : '提问' }}
                </el-tag>
              </template>
            </el-table-column>
            <el-table-column label="分类" width="100">
              <template #default="{ row }">
                <el-tag size="small" type="info" effect="plain">{{ row.category }}</el-tag>
              </template>
            </el-table-column>
            <el-table-column label="标题" prop="title" min-width="180" />
            <el-table-column label="内容预览" prop="content" min-width="200">
              <template #default="{ row }">
                <span class="content-preview">{{ row.content }}</span>
              </template>
            </el-table-column>
            <el-table-column label="操作" width="180">
              <template #default="{ row }">
                <el-button size="small" type="success" @click="handleApprove('qa', row.id)">通过</el-button>
                <el-button size="small" type="danger" @click="openRejectDialog('qa', row.id)">驳回</el-button>
              </template>
            </el-table-column>
          </el-table>
          <el-empty v-if="!qaLoading && qaList.length === 0" description="暂无待审核问答" />
        </el-tab-pane>

        <!-- Buddy Review -->
        <el-tab-pane label="待审核搭子" name="buddies">
          <el-table :data="buddyList" v-loading="buddyLoading" style="width: 100%">
            <el-table-column label="路线" prop="custom_route" min-width="150" />
            <el-table-column label="出发日期" width="120">
              <template #default="{ row }">
                {{ row.departure_date || '-' }}
              </template>
            </el-table-column>
            <el-table-column label="体能要求" width="100">
              <template #default="{ row }">
                <el-tag size="small" effect="plain">{{ row.fitness_level }}</el-tag>
              </template>
            </el-table-column>
            <el-table-column label="招募人数" width="90">
              <template #default="{ row }">
                {{ row.recruit_count }}人
              </template>
            </el-table-column>
            <el-table-column label="描述" prop="description" min-width="180">
              <template #default="{ row }">
                <span class="content-preview">{{ row.description }}</span>
              </template>
            </el-table-column>
            <el-table-column label="发布者" width="100">
              <template #default="{ row }">
                {{ row.username || '-' }}
              </template>
            </el-table-column>
            <el-table-column label="时间" prop="created_at" width="160" />
            <el-table-column label="操作" width="180">
              <template #default="{ row }">
                <el-button size="small" type="success" @click="handleApprove('buddies', row.id)">通过</el-button>
                <el-button size="small" type="danger" @click="openRejectDialog('buddies', row.id)">驳回</el-button>
              </template>
            </el-table-column>
          </el-table>
          <el-empty v-if="!buddyLoading && buddyList.length === 0" description="暂无待审核搭子" />
        </el-tab-pane>
      </el-tabs>
    </el-card>

    <!-- Reject Dialog -->
    <el-dialog v-model="rejectDialogVisible" title="驳回理由" width="440px">
      <el-input
        v-model="rejectReason"
        type="textarea"
        :rows="4"
        placeholder="请输入驳回理由..."
        maxlength="200"
        show-word-limit
      />
      <template #footer>
        <el-button @click="rejectDialogVisible = false">取消</el-button>
        <el-button type="danger" @click="handleReject">确认驳回</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<style scoped>
.admin-review {
  padding-bottom: 40px;
}

.page-title {
  font-size: 26px;
  font-weight: 700;
  margin: 0 0 24px;
  color: #333;
}

.content-preview {
  display: block;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  max-width: 200px;
  color: #999;
  font-size: 13px;
}
</style>
