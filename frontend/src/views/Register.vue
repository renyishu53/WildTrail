<script setup lang="ts">
import { computed, onBeforeUnmount, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, type FormInstance, type FormRules } from 'element-plus'
import { ArrowRight, Back, Lock, Message, Phone, User } from '@element-plus/icons-vue'
import { sendSmsCode, checkSmsCode } from '../api/modules/auth'
import { useAuthStore } from '../stores/auth'

const router = useRouter()
const authStore = useAuthStore()

const formRef = ref<FormInstance>()
const loading = ref(false)
const sending = ref(false)
const checking = ref(false)
const countdown = ref(0)
let timer: number | undefined

interface RegisterForm {
  username: string
  phone: string
  smsCode: string
  password: string
  confirmPassword: string
  identity: 'beginner' | 'senior'
}

const form = reactive<RegisterForm>({
  username: '',
  phone: '',
  smsCode: '',
  password: '',
  confirmPassword: '',
  identity: 'beginner',
})

const canSendCode = computed(() => /^1\d{10}$/.test(form.phone) && countdown.value === 0 && !sending.value)

const validateConfirmPassword = (_rule: unknown, value: string, callback: (error?: Error) => void) => {
  if (value !== form.password) {
    callback(new Error('两次输入的密码不一致'))
    return
  }
  callback()
}

const rules: FormRules<RegisterForm> = {
  username: [
    { required: true, message: '请输入用户名', trigger: 'blur' },
    { min: 2, max: 50, message: '用户名长度需为2-50个字符', trigger: 'blur' },
    {
      validator: (_rule, value, callback) => {
        if (String(value || '').toLowerCase() === 'admin') {
          callback(new Error('该用户名已被系统保留'))
          return
        }
        callback()
      },
      trigger: 'blur',
    },
  ],
  phone: [
    { required: true, message: '请输入手机号', trigger: 'blur' },
    { pattern: /^1\d{10}$/, message: '请输入正确的11位手机号', trigger: 'blur' },
  ],
  smsCode: [
    { required: true, message: '请输入短信验证码', trigger: 'blur' },
    { pattern: /^\d{4,8}$/, message: '验证码格式不正确', trigger: 'blur' },
  ],
  password: [
    { required: true, message: '请输入密码', trigger: 'blur' },
    { min: 6, message: '密码至少6个字符', trigger: 'blur' },
  ],
  confirmPassword: [
    { required: true, message: '请再次输入密码', trigger: 'blur' },
    { validator: validateConfirmPassword, trigger: 'blur' },
  ],
  identity: [{ required: true, message: '请选择户外身份', trigger: 'change' }],
}

function startCountdown(seconds: number) {
  countdown.value = seconds
  if (timer) window.clearInterval(timer)
  timer = window.setInterval(() => {
    countdown.value -= 1
    if (countdown.value <= 0 && timer) {
      window.clearInterval(timer)
      timer = undefined
    }
  }, 1000)
}

async function handleSendCode() {
  const valid = await formRef.value?.validateField(['phone']).then(() => true).catch(() => false)
  if (!valid || !canSendCode.value) return

  sending.value = true
  try {
    const res = await sendSmsCode(form.phone)
    startCountdown(res.data.data?.cooldown || 60)
    ElMessage.success('验证码已发送，请查看手机短信')
  } catch (e: unknown) {
    const msg = (e as { response?: { data?: { msg?: string } } })?.response?.data?.msg || '验证码发送失败'
    ElMessage.error(msg)
  } finally {
    sending.value = false
  }
}

async function handleRegister() {
  const valid = await formRef.value?.validate().then(() => true).catch(() => false)
  if (!valid) return

  loading.value = true
  try {
    checking.value = true
    await checkSmsCode(form.phone, form.smsCode)
    checking.value = false

    await authStore.register({
      username: form.username.trim(),
      password: form.password,
      phone: form.phone,
      sms_code: form.smsCode,
      identity: form.identity,
    })
    ElMessage.success('注册成功，欢迎加入山野智行')
    router.push('/')
  } catch (e: unknown) {
    const msg = (e as { response?: { data?: { msg?: string } } })?.response?.data?.msg || '注册失败，请稍后重试'
    ElMessage.error(msg)
  } finally {
    checking.value = false
    loading.value = false
  }
}

onBeforeUnmount(() => {
  if (timer) window.clearInterval(timer)
})
</script>

<template>
  <div class="register-page">
    <div class="register-card">
      <div class="card-header">
        <button class="back-btn" type="button" @click="router.push('/login')">
          <el-icon><Back /></el-icon>
        </button>
        <div>
          <h2 class="card-title">加入山野智行</h2>
          <p class="card-subtitle">使用手机号验证，创建你的户外出行账号</p>
        </div>
      </div>

      <el-form
        ref="formRef"
        :model="form"
        :rules="rules"
        label-position="top"
        class="register-form"
        @keydown.enter="handleRegister"
      >
        <el-form-item label="用户名" prop="username">
          <el-input
            v-model="form.username"
            :prefix-icon="User"
            size="large"
            placeholder="请输入2-50个字符"
          />
        </el-form-item>

        <el-form-item label="手机号" prop="phone">
          <el-input
            v-model="form.phone"
            :prefix-icon="Phone"
            maxlength="11"
            size="large"
            placeholder="请输入11位手机号"
          />
        </el-form-item>

        <el-form-item label="短信验证码" prop="smsCode">
          <div class="sms-row">
            <el-input
              v-model="form.smsCode"
              :prefix-icon="Message"
              maxlength="8"
              size="large"
              placeholder="请输入验证码"
            />
            <el-button
              class="sms-btn"
              size="large"
              :disabled="!canSendCode"
              :loading="sending"
              @click="handleSendCode"
            >
              {{ countdown > 0 ? `${countdown}秒后重发` : '发送验证码' }}
            </el-button>
          </div>
        </el-form-item>

        <el-form-item label="密码" prop="password">
          <el-input
            v-model="form.password"
            :prefix-icon="Lock"
            type="password"
            show-password
            size="large"
            placeholder="至少6个字符"
          />
        </el-form-item>

        <el-form-item label="确认密码" prop="confirmPassword">
          <el-input
            v-model="form.confirmPassword"
            :prefix-icon="Lock"
            type="password"
            show-password
            size="large"
            placeholder="请再次输入密码"
          />
        </el-form-item>

        <el-form-item label="户外身份" prop="identity">
          <el-segmented
            v-model="form.identity"
            block
            :options="[
              { label: '户外新手', value: 'beginner' },
              { label: '资深玩家', value: 'senior' },
            ]"
          />
        </el-form-item>

        <el-button
          type="primary"
          size="large"
          class="submit-btn"
          :loading="loading"
          @click="handleRegister"
        >
          {{ checking ? '正在校验验证码' : '注册并登录' }}
          <el-icon v-if="!loading"><ArrowRight /></el-icon>
        </el-button>
      </el-form>

      <div class="login-link">
        已有账号？
        <el-link type="primary" @click="router.push('/login')">立即登录</el-link>
      </div>
    </div>
  </div>
</template>

<style scoped>
.register-page {
  min-height: calc(100vh - 60px);
  display: grid;
  place-items: center;
  padding: 32px 16px;
  margin: -20px;
  background:
    radial-gradient(circle at 20% 15%, rgba(26, 122, 68, 0.08), transparent 32%),
    radial-gradient(circle at 82% 76%, rgba(230, 126, 34, 0.08), transparent 30%),
    #fbfaf7;
}

.register-card {
  width: min(480px, 100%);
  background: #fff;
  border: 1px solid #e8e0d5;
  border-radius: 8px;
  box-shadow: 0 12px 34px rgba(64, 48, 34, 0.1);
  padding: 32px;
}

.card-header {
  display: flex;
  gap: 14px;
  align-items: flex-start;
  margin-bottom: 26px;
}

.back-btn {
  width: 36px;
  height: 36px;
  display: grid;
  place-items: center;
  border: 1px solid #e8e0d5;
  border-radius: 8px;
  background: #faf8f5;
  color: #5d4037;
  cursor: pointer;
}

.card-title {
  margin: 0 0 6px;
  font-size: 24px;
  line-height: 1.25;
  color: #2f2924;
}

.card-subtitle {
  margin: 0;
  font-size: 14px;
  color: #7a6b5e;
}

.register-form :deep(.el-form-item__label) {
  color: #4f4036;
  font-weight: 600;
}

.sms-row {
  display: grid;
  grid-template-columns: 1fr 120px;
  gap: 10px;
  width: 100%;
}

.sms-btn {
  width: 120px;
}

.submit-btn {
  width: 100%;
  height: 44px;
  margin-top: 8px;
  font-weight: 700;
}

.login-link {
  margin-top: 20px;
  padding-top: 18px;
  border-top: 1px solid #f0ebe0;
  text-align: center;
  color: #7a6b5e;
}

@media (max-width: 520px) {
  .register-card {
    padding: 24px 18px;
  }

  .sms-row {
    grid-template-columns: 1fr;
  }

  .sms-btn {
    width: 100%;
  }
}
</style>
