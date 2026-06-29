<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, type FormInstance, type UploadRequestOptions } from 'element-plus'
import { ArrowLeft, Plus } from '@element-plus/icons-vue'
import { createRoute, getMyRouteDetail, updateRoute } from '../api/modules/routes'
import { uploadImage } from '../api/modules/uploads'
import { useAuthStore } from '../stores/auth'

const router = useRouter()
const route = useRoute()
const authStore = useAuthStore()

const formRef = ref<FormInstance>()
const submitting = ref(false)
const loading = ref(false)
const uploading = ref(false)
const imageUrls = ref<string[]>([])

const editId = computed(() => {
  const id = route.params.id
  return Array.isArray(id) ? id[0] : id
})
const isEdit = computed(() => route.name === 'RouteEdit' && !!editId.value)

const form = reactive({
  title: '',
  category: 'day_hike',
  region: '',
  distance: 0,
  elevation: 0,
  difficulty: 'medium',
  season: '全年',
  description: '',
  supplies: '',
  risk_tips: '',
  cover_image: '',
  images: '',
})

const categoryOptions = [
  { value: 'day_hike', label: '一日登山' },
  { value: 'short', label: '短途休闲' },
  { value: 'heavy', label: '重装穿越' },
  { value: 'camping', label: '露营长线' },
]

const difficultyOptions = [
  { value: 'easy', label: '简单' },
  { value: 'medium', label: '中等' },
  { value: 'hard', label: '困难' },
]

const seasonOptions = ['全年', '春季', '夏季', '秋季', '冬季']

const rules = {
  title: [
    { required: true, message: '请输入路线标题', trigger: 'blur' },
    { min: 2, max: 100, message: '标题长度 2-100 个字符', trigger: 'blur' },
  ],
  category: [{ required: true, message: '请选择路线分类', trigger: 'change' }],
  region: [{ required: true, message: '请输入地区', trigger: 'blur' }],
  distance: [{ required: true, type: 'number', min: 0.1, message: '请输入有效距离', trigger: 'blur' }],
  elevation: [{ required: true, type: 'number', min: 0, message: '请输入有效爬升', trigger: 'blur' }],
  difficulty: [{ required: true, message: '请选择难度', trigger: 'change' }],
  season: [{ required: true, message: '请选择适合季节', trigger: 'change' }],
  description: [
    { required: true, message: '请输入路线介绍', trigger: 'blur' },
    { min: 10, message: '路线介绍至少 10 个字符', trigger: 'blur' },
  ],
}

async function handleUpload(options: UploadRequestOptions) {
  uploading.value = true
  try {
    const res = await uploadImage(options.file as File, 'routes')
    const url = res.data?.data?.url
    if (url) {
      imageUrls.value.push(url)
      form.images = imageUrls.value.join(',')
      if (!form.cover_image) form.cover_image = url
      ElMessage.success('图片上传成功')
    }
  } catch (e: any) {
    ElMessage.error(e.response?.data?.msg || e.message || '图片上传失败')
  } finally {
    uploading.value = false
  }
}

function removeImage(url: string) {
  imageUrls.value = imageUrls.value.filter((item) => item !== url)
  form.images = imageUrls.value.join(',')
  if (form.cover_image === url) form.cover_image = imageUrls.value[0] || ''
}

async function handleSubmit() {
  const valid = await formRef.value?.validate().catch(() => false)
  if (!valid) return

  if (!authStore.isLoggedIn) {
    ElMessage.warning('请先登录')
    router.push({ path: '/login', query: { redirect: '/routes/post' } })
    return
  }

  submitting.value = true
  try {
    const payload = {
      title: form.title.trim(),
      category: form.category,
      region: form.region.trim(),
      distance: Number(form.distance),
      elevation: Number(form.elevation),
      difficulty: form.difficulty,
      season: form.season,
      description: form.description.trim(),
      supplies: form.supplies.trim(),
      risk_tips: form.risk_tips.trim(),
      cover_image: form.cover_image,
      images: imageUrls.value,
    }
    if (isEdit.value) {
      await updateRoute(editId.value, payload)
    } else {
      await createRoute(payload)
    }
    ElMessage.success(isEdit.value ? '路线已更新，等待管理员重新审核' : '路线已提交，等待管理员审核')
    router.push('/profile?tab=routes')
  } catch (e: any) {
    ElMessage.error(e.response?.data?.msg || e.message || '提交失败，请稍后重试')
  } finally {
    submitting.value = false
  }
}

async function loadEditData() {
  if (!isEdit.value) return
  loading.value = true
  try {
    const res = await getMyRouteDetail(editId.value)
    const data = res.data?.data as Record<string, any>
    form.title = data?.title || ''
    form.category = data?.category || 'day_hike'
    form.region = data?.region || ''
    form.distance = Number(data?.distance || 0)
    form.elevation = Number(data?.elevation || 0)
    form.difficulty = data?.difficulty || 'medium'
    form.season = data?.season || '全年'
    form.description = data?.description || ''
    form.supplies = data?.supplies || ''
    form.risk_tips = data?.risk_tips || ''
    imageUrls.value = Array.isArray(data?.images)
      ? data.images
      : String(data?.images || '').split(',').map((item) => item.trim()).filter(Boolean)
    form.images = imageUrls.value.join(',')
    form.cover_image = data?.cover_image || imageUrls.value[0] || ''
  } catch (e: any) {
    ElMessage.error(e.response?.data?.msg || e.message || '路线不存在或无权编辑')
    router.replace('/profile?tab=routes')
  } finally {
    loading.value = false
  }
}

onMounted(loadEditData)
</script>

<template>
  <div class="route-post-page">
    <el-card v-loading="loading" class="post-card" shadow="never">
      <template #header>
        <div class="card-header">
          <h2>{{ isEdit ? '编辑路线' : '发布路线' }}</h2>
          <el-button @click="router.push('/routes')">
            <el-icon><ArrowLeft /></el-icon>
            返回
          </el-button>
        </div>
      </template>

      <el-form ref="formRef" :model="form" :rules="rules" label-position="top">
        <el-form-item label="路线标题" prop="title">
          <el-input v-model="form.title" maxlength="100" show-word-limit placeholder="例如：武功山金顶两日徒步" />
        </el-form-item>

        <div class="form-grid">
          <el-form-item label="路线分类" prop="category">
            <el-select v-model="form.category" class="full-control">
              <el-option v-for="item in categoryOptions" :key="item.value" :label="item.label" :value="item.value" />
            </el-select>
          </el-form-item>
          <el-form-item label="地区" prop="region">
            <el-input v-model="form.region" placeholder="例如：江西萍乡 / 浙江临安" />
          </el-form-item>
          <el-form-item label="难度" prop="difficulty">
            <el-select v-model="form.difficulty" class="full-control">
              <el-option v-for="item in difficultyOptions" :key="item.value" :label="item.label" :value="item.value" />
            </el-select>
          </el-form-item>
          <el-form-item label="适合季节" prop="season">
            <el-select v-model="form.season" class="full-control" filterable allow-create default-first-option>
              <el-option v-for="item in seasonOptions" :key="item" :label="item" :value="item" />
            </el-select>
          </el-form-item>
          <el-form-item label="距离（km）" prop="distance">
            <el-input-number v-model="form.distance" :min="0" :precision="1" :step="1" class="full-control" />
          </el-form-item>
          <el-form-item label="累计爬升（m）" prop="elevation">
            <el-input-number v-model="form.elevation" :min="0" :step="50" class="full-control" />
          </el-form-item>
        </div>

        <el-form-item label="路线图片">
          <div class="image-uploader">
            <div v-if="imageUrls.length" class="image-preview-list">
              <div v-for="url in imageUrls" :key="url" class="image-preview">
                <el-image :src="url" fit="cover" />
                <div class="image-actions">
                  <el-button link type="primary" @click="form.cover_image = url">设为封面</el-button>
                  <el-button link type="danger" @click="removeImage(url)">删除</el-button>
                </div>
                <el-tag v-if="form.cover_image === url" class="cover-tag" size="small" type="success">封面</el-tag>
              </div>
            </div>
            <el-upload :show-file-list="false" :http-request="handleUpload" accept="image/*">
              <el-button :loading="uploading">
                <el-icon><Plus /></el-icon>
                上传图片
              </el-button>
            </el-upload>
          </div>
        </el-form-item>

        <el-form-item label="路线介绍" prop="description">
          <el-input
            v-model="form.description"
            type="textarea"
            :rows="7"
            maxlength="5000"
            show-word-limit
            placeholder="描述路线起终点、路况、补给点、轨迹特点、适合人群等"
          />
        </el-form-item>

        <el-form-item label="装备建议">
          <el-input
            v-model="form.supplies"
            type="textarea"
            :rows="4"
            maxlength="2000"
            show-word-limit
            placeholder="例如：登山杖、防滑鞋、冲锋衣、头灯、雨具、2L 饮水"
          />
        </el-form-item>

        <el-form-item label="风险提示">
          <el-input
            v-model="form.risk_tips"
            type="textarea"
            :rows="4"
            maxlength="2000"
            show-word-limit
            placeholder="例如：岔路多、雨后湿滑、部分路段无手机信号、注意天气变化"
          />
        </el-form-item>

        <div class="form-actions">
          <el-button size="large" @click="router.push('/routes')">取消</el-button>
          <el-button type="primary" size="large" :loading="submitting" @click="handleSubmit">
            {{ isEdit ? '保存并重新提交审核' : '提交审核' }}
          </el-button>
        </div>
      </el-form>
    </el-card>
  </div>
</template>

<style scoped>
.route-post-page {
  max-width: 920px;
  margin: 0 auto;
  padding-bottom: 40px;
}

.post-card {
  border-radius: 8px;
}

.card-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}

.card-header h2 {
  margin: 0;
  color: #222;
  font-size: 20px;
}

.form-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 0 18px;
}

.full-control {
  width: 100%;
}

.image-uploader {
  display: grid;
  gap: 12px;
}

.image-preview-list {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(150px, 1fr));
  gap: 12px;
}

.image-preview {
  position: relative;
  overflow: hidden;
  border: 1px solid #ebeef5;
  border-radius: 8px;
  background: #fff;
}

.image-preview .el-image {
  display: block;
  width: 100%;
  height: 110px;
}

.image-actions {
  display: flex;
  justify-content: space-between;
  padding: 6px 8px;
}

.cover-tag {
  position: absolute;
  top: 8px;
  left: 8px;
}

.form-actions {
  display: flex;
  justify-content: flex-end;
  gap: 12px;
  padding-top: 8px;
}

@media (max-width: 720px) {
  .form-grid {
    grid-template-columns: 1fr;
  }
}
</style>
