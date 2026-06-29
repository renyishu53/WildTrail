<script setup lang="ts">
import { computed, onMounted, ref, reactive } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { createQA, getQADetail, updateQA } from '../api/modules/qa'
import { useAuthStore } from '../stores/auth'
import { ElMessage, type FormInstance } from 'element-plus'

const router = useRouter()
const route = useRoute()
const authStore = useAuthStore()

const submitting = ref(false)
const loading = ref(false)
const formRef = ref<FormInstance>()

const editId = computed(() => {
  const id = route.params.id
  return Array.isArray(id) ? id[0] : id
})
const isEdit = computed(() => route.name === 'QAEdit' && !!editId.value)

const form = reactive({
  type: 'question',
  category: '',
  title: '',
  content: '',
})

const typeOptions = [
  { label: '经验分享', value: 'experience' },
  { label: '提问', value: 'question' },
]

const categoryOptions = [
  { label: '路线攻略', value: 'risk' },
  { label: '装备评测', value: 'clothing' },
  { label: '安全须知', value: 'emergency' },
  { label: '营地推荐', value: 'beginner' },
  { label: '路餐分享', value: 'maintenance' },
  { label: '其他', value: 'team' },
]

const rules = {
  type: [{ required: true, message: '请选择类型', trigger: 'change' }],
  category: [{ required: true, message: '请选择分类', trigger: 'change' }],
  title: [
    { required: true, message: '请输入标题', trigger: 'blur' },
    { min: 2, max: 100, message: '标题长度 2-100 字', trigger: 'blur' },
  ],
  content: [
    { required: true, message: '请输入内容', trigger: 'blur' },
    { min: 10, message: '内容至少 10 个字符', trigger: 'blur' },
  ],
}

async function handleSubmit() {
  const valid = await formRef.value?.validate().catch(() => false)
  if (!valid) return

  if (!authStore.isLoggedIn) {
    ElMessage.warning('请先登录')
    router.push('/login')
    return
  }

  submitting.value = true
  try {
    const payload = {
      type: form.type,
      category: form.category,
      title: form.title,
      content: form.content,
    }
    const res = isEdit.value ? await updateQA(editId.value, payload) : await createQA(payload)
    ElMessage.success(isEdit.value ? '内容已更新' : (res.data?.msg || '发布成功'))
    const id = isEdit.value ? editId.value : res.data?.data?.id
    if (id) {
      router.push(`/qa/${id}`)
    } else {
      router.push('/qa')
    }
  } catch (e: any) {
    ElMessage.error(e.response?.data?.msg || e.message || '保存失败，请重试')
  } finally {
    submitting.value = false
  }
}

async function loadEditData() {
  if (!isEdit.value) return
  loading.value = true
  try {
    const res = await getQADetail(editId.value)
    const data = res.data?.data
    if (data?.user_id && data.user_id !== authStore.user?.id) {
      ElMessage.error('无权编辑该内容')
      router.replace('/qa')
      return
    }
    form.type = data?.type || 'question'
    form.category = data?.category || ''
    form.title = data?.title || ''
    form.content = data?.content || ''
  } catch (e: any) {
    ElMessage.error(e.response?.data?.msg || e.message || '内容不存在或已被删除')
    router.replace('/qa')
  } finally {
    loading.value = false
  }
}
function goBack() {
  router.back()
}

onMounted(loadEditData)
</script>

<template>
  <div class="qa-post-page">
    <el-card v-loading="loading" class="post-card" shadow="never">
      <template #header>
        <div class="card-header">
          <h2>{{ isEdit ? '编辑内容' : '发布内容' }}</h2>
          <el-button @click="goBack">返回</el-button>
        </div>
      </template>

      <el-form
        ref="formRef"
        :model="form"
        :rules="rules"
        label-width="90px"
        label-position="top"
      >
        <el-form-item label="类型" prop="type">
          <el-radio-group v-model="form.type">
            <el-radio v-for="item in typeOptions" :key="item.value" :value="item.value">
              {{ item.label }}
            </el-radio>
          </el-radio-group>
        </el-form-item>

        <el-form-item label="分类" prop="category">
          <el-select v-model="form.category" placeholder="选择分类" style="width: 320px">
            <el-option
              v-for="opt in categoryOptions"
              :key="opt.value"
              :label="opt.label"
              :value="opt.value"
            />
          </el-select>
        </el-form-item>

        <el-form-item label="标题" prop="title">
          <el-input
            v-model="form.title"
            placeholder="请输入标题..."
            maxlength="100"
            show-word-limit
          />
        </el-form-item>

        <el-form-item label="内容" prop="content">
          <el-input
            v-model="form.content"
            type="textarea"
            :rows="10"
            placeholder="详细描述你的经验或问题..."
            maxlength="5000"
            show-word-limit
          />
        </el-form-item>

        <el-form-item>
          <el-button type="primary" size="large" :loading="submitting" @click="handleSubmit">
            {{ isEdit ? '保存修改' : '发布' }}
          </el-button>
          <el-button size="large" @click="goBack">取消</el-button>
        </el-form-item>
      </el-form>
    </el-card>
  </div>
</template>

<style scoped>
.qa-post-page {
  padding-bottom: 40px;
  max-width: 820px;
  margin: 0 auto;
}

.post-card {
  border-radius: 8px;
}

.card-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.card-header h2 {
  margin: 0;
  font-size: 20px;
  color: #222;
}
</style>
