<script setup lang="ts">
import { ref, reactive, computed, onBeforeUnmount } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { useAuthStore } from '../stores/auth'
import { ElMessage, type FormInstance, type FormRules } from 'element-plus'
import { User, Lock, Sunny, ArrowRight } from '@element-plus/icons-vue'
import { sendLoginSmsCode } from '../api/modules/auth'

const router = useRouter()
const route = useRoute()
const authStore = useAuthStore()

const formRef = ref<FormInstance>()
const loading = ref<boolean>(false)
const isAdminLogin = ref<boolean>(false)
const loginMode = ref<'password' | 'sms'>('password')
const sendingCode = ref<boolean>(false)
const countdown = ref<number>(0)
let countdownTimer: number | undefined

interface LoginForm {
  username: string
  password: string
  phone: string
  smsCode: string
}

const form = reactive<LoginForm>({
  username: '',
  password: '',
  phone: '',
  smsCode: '',
})

const rules: FormRules<LoginForm> = {
  username: [
    { required: true, message: '请输入用户名', trigger: 'blur' },
    { min: 2, max: 50, message: '用户名长度 2-50 个字符', trigger: 'blur' },
  ],
  password: [
    { required: true, message: '请输入密码', trigger: 'blur' },
    { min: 6, message: '密码至少 6 个字符', trigger: 'blur' },
  ],
  phone: [
    { required: true, message: '请输入手机号', trigger: 'blur' },
    { pattern: /^1\d{10}$/, message: '手机号格式不正确', trigger: 'blur' },
  ],
  smsCode: [
    { required: true, message: '请输入短信验证码', trigger: 'blur' },
    { pattern: /^\d{4,8}$/, message: '验证码格式不正确', trigger: 'blur' },
  ],
}

const pageTitle = computed<string>(() => isAdminLogin.value ? '管理员登录' : '欢迎回来')
const pageSubtitle = computed<string>(() => isAdminLogin.value ? '系统管理后台入口' : '登录山野智行，开启户外探索')

async function handleLogin(): Promise<void> {
  const fields = !isAdminLogin.value && loginMode.value === 'sms' ? ['phone', 'smsCode'] : ['username', 'password']
  const valid = await formRef.value!.validateField(fields).then(() => true).catch(() => false)
  if (!valid) return

  loading.value = true
  try {
    const result = !isAdminLogin.value && loginMode.value === 'sms'
      ? await authStore.loginBySms(form.phone, form.smsCode)
      : await authStore.login(form.username, form.password)

    ElMessage.success(`登录成功，${result.user.role === 'admin' ? '欢迎管理员' : '欢迎回来'}`)

    if (result.user.role === 'admin') {
      router.push('/admin')
      return
    }

    const redirect = (route.query.redirect as string) || result.redirectHint || '/'
    router.push(redirect)
  } catch (e: unknown) {
    const msg = (e as { response?: { data?: { msg?: string } } })?.response?.data?.msg || '登录失败，请检查用户名和密码'
    ElMessage.error(msg)
  } finally {
    loading.value = false
  }
}

function startCountdown(seconds: number) {
  countdown.value = seconds
  if (countdownTimer) window.clearInterval(countdownTimer)
  countdownTimer = window.setInterval(() => {
    countdown.value -= 1
    if (countdown.value <= 0 && countdownTimer) {
      window.clearInterval(countdownTimer)
      countdownTimer = undefined
    }
  }, 1000)
}

async function handleSendCode() {
  const valid = await formRef.value?.validateField(['phone']).then(() => true).catch(() => false)
  if (!valid || countdown.value > 0) return

  sendingCode.value = true
  try {
    const res = await sendLoginSmsCode(form.phone)
    startCountdown(Number(res.data?.data?.cooldown || 60))
    ElMessage.success('验证码已发送，请查看手机短信')
  } catch (e: unknown) {
    const msg = (e as { response?: { data?: { msg?: string } } })?.response?.data?.msg || '验证码发送失败'
    ElMessage.error(msg)
  } finally {
    sendingCode.value = false
  }
}

onBeforeUnmount(() => {
  if (countdownTimer) window.clearInterval(countdownTimer)
})
</script>

<template>
  <div class="login-page">
    <!-- 背景装饰层 -->
    <div class="bg-layer">
      <div class="topo-pattern"></div>
      <div class="bg-gradient"></div>
    </div>

    <!-- 左侧品牌区 -->
    <div class="brand-panel">
      <div class="brand-content">
        <div class="brand-icon">
          <el-icon :size="48"><Sunny /></el-icon>
        </div>
        <h1 class="brand-name">山野智行</h1>
        <p class="brand-tagline">探索山野，智慧出行</p>
        <div class="brand-divider"></div>
        <p class="brand-desc">
          一站式户外出行平台<br />
          路线分享 · 装备交易 · 组队出行 · AI 助手
        </p>
      </div>
      <div class="brand-footer">
        <span class="brand-version">v2.0</span>
      </div>
    </div>

    <!-- 右侧登录区 -->
    <div class="login-panel">
      <div class="login-card">
        <!-- 角色切换标签 -->
        <div class="role-tabs">
          <button
            :class="['role-tab', { active: !isAdminLogin }]"
            type="button"
            @click="isAdminLogin = false"
          >
            <el-icon><User /></el-icon>
            <span>用户登录</span>
          </button>
          <button
            :class="['role-tab', { active: isAdminLogin }]"
            type="button"
            @click="isAdminLogin = true"
          >
            <el-icon><Lock /></el-icon>
            <span>管理员</span>
          </button>
        </div>

        <h2 class="login-title">{{ pageTitle }}</h2>
        <p class="login-subtitle">{{ pageSubtitle }}</p>

        <div v-if="!isAdminLogin" class="login-mode-tabs">
          <button :class="['mode-tab', { active: loginMode === 'password' }]" type="button" @click="loginMode = 'password'">密码登录</button>
          <button :class="['mode-tab', { active: loginMode === 'sms' }]" type="button" @click="loginMode = 'sms'">手机号登录</button>
        </div>

        <el-form
          ref="formRef"
          :model="form"
          :rules="rules"
          label-position="top"
          class="login-form"
          @submit.prevent
          @keydown.enter.prevent="handleLogin"
        >
          <template v-if="isAdminLogin || loginMode === 'password'">
            <el-form-item label="用户名" prop="username">
              <el-input
                v-model="form.username"
                :placeholder="isAdminLogin ? '请输入管理员账号' : '请输入用户名'"
                :prefix-icon="User"
                size="large"
                class="custom-input"
              />
            </el-form-item>

            <el-form-item label="密码" prop="password">
              <el-input
                v-model="form.password"
                type="password"
                :placeholder="isAdminLogin ? '请输入管理员密码' : '请输入密码'"
                :prefix-icon="Lock"
                show-password
                size="large"
                class="custom-input"
              />
            </el-form-item>
          </template>

          <template v-else>
            <el-form-item label="手机号" prop="phone">
              <el-input
                v-model="form.phone"
                placeholder="请输入注册手机号"
                :prefix-icon="User"
                size="large"
                class="custom-input"
              />
            </el-form-item>

            <el-form-item label="短信验证码" prop="smsCode">
              <div class="sms-row">
                <el-input
                  v-model="form.smsCode"
                  placeholder="请输入验证码"
                  :prefix-icon="Lock"
                  size="large"
                  class="custom-input"
                />
                <el-button class="sms-btn" native-type="button" :loading="sendingCode" :disabled="countdown > 0" @click="handleSendCode">
                  {{ countdown > 0 ? `${countdown}秒后重发` : '发送验证码' }}
                </el-button>
              </div>
            </el-form-item>
          </template>

          <el-form-item>
            <el-button
              type="primary"
              native-type="button"
              size="large"
              :loading="loading"
              @click="handleLogin"
              class="login-btn"
            >
              {{ isAdminLogin ? '管理员登录' : loginMode === 'sms' ? '验证码登录' : '登 录' }}
              <el-icon v-if="!loading"><ArrowRight /></el-icon>
            </el-button>
          </el-form-item>
        </el-form>

        <div v-if="!isAdminLogin" class="register-link">
          还没有账号？
          <el-link type="primary" @click="router.push('/register')">立即注册</el-link>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
/* ─── 页面布局 ─── */
.login-page {
  display: flex;
  min-height: calc(100vh - 60px);
  position: relative;
  overflow: hidden;
  margin: -20px;
}

/* ─── 背景层 ─── */
.bg-layer {
  position: absolute;
  inset: 0;
  z-index: 0;
  pointer-events: none;
}

.bg-gradient {
  position: absolute;
  inset: 0;
  background:
    radial-gradient(ellipse at 15% 20%, rgba(26, 122, 68, 0.06) 0%, transparent 55%),
    radial-gradient(ellipse at 85% 75%, rgba(139, 105, 20, 0.05) 0%, transparent 55%),
    radial-gradient(ellipse at 50% 50%, rgba(230, 126, 34, 0.03) 0%, transparent 70%);
}

.topo-pattern {
  position: absolute;
  inset: 0;
  opacity: 0.03;
  background-image:
    repeating-linear-gradient(0deg, transparent, transparent 39px, #1a7a44 39px, #1a7a44 40px),
    repeating-linear-gradient(90deg, transparent, transparent 39px, #1a7a44 39px, #1a7a44 40px),
    repeating-linear-gradient(45deg, transparent, transparent 19px, #8B6914 19px, #8B6914 20px),
    repeating-linear-gradient(-45deg, transparent, transparent 19px, #8B6914 19px, #8B6914 20px);
  mask-image: radial-gradient(ellipse at 50% 50%, black 30%, transparent 70%);
}

/* ─── 左侧品牌区 ─── */
.brand-panel {
  flex: 1;
  display: flex;
  flex-direction: column;
  justify-content: center;
  align-items: center;
  position: relative;
  z-index: 1;
  padding: 60px;
  background: linear-gradient(165deg, #1a5c34 0%, #1a7a44 40%, #1e8c4e 100%);
  clip-path: polygon(0 0, 100% 0, 85% 100%, 0 100%);
}

.brand-content {
  text-align: center;
  color: #fff;
}

.brand-icon {
  width: 88px;
  height: 88px;
  margin: 0 auto 24px;
  background: rgba(255, 255, 255, 0.15);
  border-radius: 24px;
  display: flex;
  align-items: center;
  justify-content: center;
  backdrop-filter: blur(10px);
  border: 1px solid rgba(255, 255, 255, 0.2);
}

.brand-icon .el-icon {
  color: #fff;
}

.brand-name {
  font-size: 42px;
  font-weight: 800;
  letter-spacing: 8px;
  margin-bottom: 8px;
  text-shadow: 0 2px 12px rgba(0, 0, 0, 0.2);
}

.brand-tagline {
  font-size: 16px;
  color: rgba(255, 255, 255, 0.85);
  letter-spacing: 4px;
  margin-bottom: 32px;
}

.brand-divider {
  width: 60px;
  height: 2px;
  background: rgba(255, 255, 255, 0.4);
  margin: 0 auto 32px;
}

.brand-desc {
  font-size: 14px;
  color: rgba(255, 255, 255, 0.7);
  line-height: 2;
  letter-spacing: 1px;
}

.brand-footer {
  position: absolute;
  bottom: 40px;
  left: 80px;
}

.brand-version {
  color: rgba(255, 255, 255, 0.4);
  font-size: 13px;
  letter-spacing: 2px;
}

/* ─── 右侧登录区 ─── */
.login-panel {
  flex: 1;
  display: flex;
  justify-content: center;
  align-items: center;
  position: relative;
  z-index: 1;
  padding: 40px;
}

.login-card {
  width: 420px;
  max-width: 90%;
}

/* ─── 角色切换标签 ─── */
.role-tabs {
  display: flex;
  gap: 0;
  margin-bottom: 32px;
  background: #e8e0d5;
  border-radius: 12px;
  padding: 4px;
}

.role-tab {
  flex: 1;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  padding: 10px 16px;
  border: none;
  border-radius: 10px;
  background: transparent;
  color: #8d6e63;
  font-size: 14px;
  font-weight: 500;
  cursor: pointer;
  transition: all 0.3s ease;
  font-family: inherit;
}

.role-tab:hover {
  color: #5d4037;
}

.role-tab.active {
  background: #fff;
  color: #1a7a44;
  font-weight: 700;
  box-shadow: 0 2px 8px rgba(93, 64, 55, 0.12);
}

.role-tab .el-icon {
  font-size: 16px;
}

/* ─── 标题 ─── */
.login-title {
  font-size: 26px;
  font-weight: 700;
  color: #3e3232;
  margin-bottom: 6px;
  text-align: center;
}

.login-subtitle {
  font-size: 14px;
  color: #8d6e63;
  text-align: center;
  margin-bottom: 20px;
}

.login-mode-tabs {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 6px;
  padding: 4px;
  margin-bottom: 20px;
  background: #f1ebe3;
  border-radius: 10px;
}

.mode-tab {
  height: 34px;
  border: 0;
  border-radius: 8px;
  background: transparent;
  color: #8d6e63;
  font-weight: 600;
  cursor: pointer;
}

.mode-tab.active {
  background: #fff;
  color: #1a7a44;
  box-shadow: 0 2px 8px rgba(93, 64, 55, 0.1);
}

/* ─── 表单 ─── */
.login-form {
  margin-bottom: 0;
}

.login-form :deep(.el-form-item__label) {
  color: #5d4037;
  font-weight: 600;
  font-size: 13px;
}

.custom-input :deep(.el-input__wrapper) {
  border-radius: 10px;
  box-shadow: 0 0 0 1px #e8e0d5 inset;
  background: #faf8f5;
  transition: all 0.3s ease;
}

.custom-input :deep(.el-input__wrapper:hover) {
  box-shadow: 0 0 0 1px #c8b89a inset;
}

.custom-input :deep(.el-input__wrapper.is-focus) {
  box-shadow: 0 0 0 2px rgba(26, 122, 68, 0.25) inset;
}

.sms-row {
  display: grid;
  grid-template-columns: 1fr 116px;
  gap: 10px;
  width: 100%;
}

.sms-btn {
  height: 40px;
  border-radius: 10px;
}

.login-btn {
  width: 100%;
  height: 46px;
  border-radius: 10px;
  font-size: 16px;
  font-weight: 700;
  letter-spacing: 4px;
  background: linear-gradient(135deg, #1a7a44 0%, #219a52 100%);
  border: none;
  box-shadow: 0 4px 14px rgba(26, 122, 68, 0.3);
  transition: all 0.3s ease;
  margin-top: 8px;
}

.login-btn:hover {
  transform: translateY(-1px);
  box-shadow: 0 6px 20px rgba(26, 122, 68, 0.4);
}

.login-btn:active {
  transform: translateY(0);
}

/* ─── 注册链接 ─── */
.register-link {
  text-align: center;
  font-size: 14px;
  color: #8d6e63;
  margin-top: 16px;
}

.register-link .el-link {
  font-weight: 600;
  color: #1a7a44;
}

/* ─── 响应式 ─── */
@media (max-width: 768px) {
  .brand-panel {
    display: none;
  }

  .login-panel {
    flex: 1;
    padding: 24px;
  }

  .login-card {
    width: 100%;
  }

  .sms-row {
    grid-template-columns: 1fr;
  }
}
</style>
