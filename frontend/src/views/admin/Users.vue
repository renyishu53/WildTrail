<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { getAdminUsers, banUser } from '../../api/modules/admin'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Search } from '@element-plus/icons-vue'
import type { UserInfo } from '../../types'

const loading = ref<boolean>(false)
const list = ref<UserInfo[]>([])
const total = ref<number>(0)
const page = ref<number>(1)
const pageSize = ref<number>(10)
const searchKeyword = ref<string>('')

const identityMap: Record<string, { label: string; type: string }> = {
  senior: { label: '资深', type: 'warning' },
  beginner: { label: '新手', type: 'success' },
}

const roleMap: Record<string, { label: string; type: string }> = {
  admin: { label: '管理员', type: 'danger' },
  user: { label: '用户', type: 'info' },
}

const statusMap: Record<string, { label: string; type: string }> = {
  active: { label: '正常', type: 'success' },
  banned: { label: '已封禁', type: 'danger' },
}

async function fetchData() {
  loading.value = true
  try {
    const params = {
      page: page.value,
      page_size: pageSize.value,
      keyword: searchKeyword.value || undefined,
    }
    const res = await getAdminUsers(params)
    list.value = res.data?.data?.list || []
    total.value = res.data?.data?.total || 0
  } catch (e: any) {
    ElMessage.error(e.response?.data?.msg || e.message || '加载用户列表失败')
    list.value = []
  } finally {
    loading.value = false
  }
}

function handleSearch() {
  page.value = 1
  fetchData()
}

function handlePageChange(val: number) {
  page.value = val
  fetchData()
}

async function handleToggleBan(row: UserInfo) {
  const action = row.status === 'banned' ? 'unban' : 'ban'
  const confirmText = action === 'ban' ? '确定封禁该用户吗？' : '确定解封该用户吗？'
  try {
    await ElMessageBox.confirm(confirmText, '确认操作', {
      confirmButtonText: '确定',
      cancelButtonText: '取消',
      type: 'warning',
    })
    await banUser(row.id, action)
    ElMessage.success(action === 'ban' ? '已封禁' : '已解封')
    fetchData()
  } catch (e: any) {
    if (e !== 'cancel') ElMessage.error(e.response?.data?.msg || e.message || '操作失败')
  }
}

onMounted(() => fetchData())
</script>

<template>
  <div class="admin-users">
    <h1 class="page-title">用户管理</h1>

    <el-card shadow="never">
      <!-- Search -->
      <div class="search-row">
        <el-input
          v-model="searchKeyword"
          placeholder="搜索用户名..."
          style="width: 260px"
          clearable
          @keydown.enter="handleSearch"
        >
          <template #append>
            <el-button @click="handleSearch">
              <el-icon><Search /></el-icon>
            </el-button>
          </template>
        </el-input>
      </div>

      <el-table :data="list" v-loading="loading" style="width: 100%">
        <el-table-column label="ID" prop="id" width="70" />
        <el-table-column label="用户名" prop="username" min-width="120" />
        <el-table-column label="手机号" prop="phone" width="130" />
        <el-table-column label="角色" width="90">
          <template #default="{ row }">
            <el-tag
              :type="roleMap[row.role as string]?.type || 'info'"
              size="small"
              effect="plain"
            >
              {{ roleMap[row.role as string]?.label || row.role || '-' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="身份" width="90">
          <template #default="{ row }">
            <el-tag
              :type="identityMap[row.identity as string]?.type || 'success'"
              size="small"
              effect="plain"
            >
              {{ identityMap[row.identity as string]?.label || row.identity || '新手' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="状态" width="90">
          <template #default="{ row }">
            <el-tag
              :type="statusMap[row.status as string]?.type || 'success'"
              size="small"
            >
              {{ statusMap[row.status as string]?.label || row.status || '-' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="注册时间" width="170">
          <template #default="{ row }">
            {{ row.created_at || '-' }}
          </template>
        </el-table-column>
        <el-table-column label="操作" width="100">
          <template #default="{ row }">
            <el-button
              v-if="row.role !== 'admin'"
              :type="row.status === 'banned' ? 'success' : 'danger'"
              size="small"
              @click="handleToggleBan(row)"
            >
              {{ row.status === 'banned' ? '解封' : '封禁' }}
            </el-button>
          </template>
        </el-table-column>
      </el-table>

      <div class="pagination-wrap" v-if="total > pageSize">
        <el-pagination
          v-model:current-page="page"
          :page-size="pageSize"
          :total="total"
          layout="prev, pager, next, total"
          @current-change="handlePageChange"
        />
      </div>
    </el-card>
  </div>
</template>

<style scoped>
.admin-users {
  padding-bottom: 40px;
}

.page-title {
  font-size: 26px;
  font-weight: 700;
  margin: 0 0 24px;
  color: #333;
}

.search-row {
  margin-bottom: 16px;
}

.pagination-wrap {
  display: flex;
  justify-content: center;
  margin-top: 20px;
}
</style>
