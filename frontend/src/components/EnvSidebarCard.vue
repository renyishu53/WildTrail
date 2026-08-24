<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { ElMessage } from 'element-plus'
import {
  Location, Sunny, Cloudy, MostlyCloudy, Lightning, Pouring, Drizzling,
  Refresh, Edit, Position, CaretBottom, CaretTop,
} from '@element-plus/icons-vue'
import { useLocation } from '../composables/useLocation'
import { getWeatherCurrent } from '../api/modules/weather'
import type { EnvCurrent } from '../api/modules/weather'

const { location, status, updatedAt, errorMsg, locateWithGps, setManual, init } = useLocation()

const env = ref<EnvCurrent | null>(null)
const weatherLoading = ref(false)
const weatherError = ref('')
const showDetail = ref(false)
const switchVisible = ref(false)
const switchKeyword = ref('')
const switching = ref(false)

// 天气查询城市：优先当前定位城市，否则默认杭州
const weatherCity = computed(() => location.value?.city || '杭州市')
const locationLabel = computed(() => {
  const loc = location.value
  if (!loc) return ''
  if (loc.district) return `${loc.city || ''}${loc.district}`
  return loc.city || loc.name || ''
})

const statusText = computed(() => {
  switch (status.value) {
    case 'locating': return '正在获取当前位置'
    case 'located': return '设备定位'
    case 'manual': return '手动选择'
    case 'ip': return '根据网络位置推测，精度较低'
    case 'denied': return errorMsg.value || '未获得定位权限'
    case 'failed': return errorMsg.value || '暂时无法获取当前位置'
    default: return '尚未定位'
  }
})

const weatherIcon = computed(() => {
  const text = env.value?.weather?.weather || ''
  if (text.includes('雷')) return Lightning
  if (text.includes('暴雨') || text.includes('大雨')) return Pouring
  if (text.includes('雨')) return Drizzling
  if (text === '晴') return Sunny
  if (text === '多云') return Cloudy
  return MostlyCloudy
})

const updatedLabel = computed(() => {
  if (!updatedAt.value) return ''
  const d = new Date(updatedAt.value)
  return `${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`
})

async function loadWeather() {
  weatherLoading.value = true
  weatherError.value = ''
  try {
    const res = await getWeatherCurrent(weatherCity.value)
    env.value = res.data.data
  } catch (e) {
    env.value = null
    weatherError.value = (e as Error).message || '天气服务暂时不可用'
  } finally {
    weatherLoading.value = false
  }
}

async function handleSwitch() {
  if (!switchKeyword.value.trim()) return
  switching.value = true
  try {
    await setManual(switchKeyword.value.trim())
    switchVisible.value = false
    switchKeyword.value = ''
  } catch (e) {
    ElMessage.warning((e as Error).message || '地点解析失败，请检查名称')
  } finally {
    switching.value = false
  }
}

watch(weatherCity, loadWeather)

onMounted(() => {
  init()
  loadWeather()
})
</script>

<template>
  <div class="env-card" aria-label="行前环境信息">
    <!-- 定位区 -->
    <div class="env-loc-row">
      <el-icon :size="16" class="env-loc-icon"><Location /></el-icon>
      <div class="env-loc-text">
        <strong v-if="location">{{ locationLabel }}</strong>
        <span v-else>未定位</span>
        <small class="env-loc-status">
          <template v-if="status === 'locating'">正在获取当前位置…</template>
          <template v-else-if="updatedLabel">定位已更新 {{ updatedLabel }} · {{ statusText }}</template>
          <template v-else>{{ statusText }}</template>
        </small>
      </div>
    </div>

    <div class="env-actions">
      <button class="env-btn" aria-label="重新定位" title="重新定位" @click="locateWithGps">
        <el-icon :size="13"><Refresh /></el-icon> 重新定位
      </button>
      <button class="env-btn" aria-label="切换地点" title="切换地点" @click="switchVisible = true">
        <el-icon :size="13"><Edit /></el-icon> 切换地点
      </button>
      <button class="env-btn" aria-label="展开定位详情" title="展开定位详情" @click="showDetail = !showDetail">
        <el-icon :size="13"><CaretBottom v-if="!showDetail" /><CaretTop v-else /></el-icon>
      </button>
    </div>

    <!-- 定位详情（展开） -->
    <div v-if="showDetail && location" class="env-detail">
      <p v-if="location.longitude != null">经度：{{ location.longitude.toFixed(6) }}</p>
      <p v-if="location.latitude != null">纬度：{{ location.latitude.toFixed(6) }}</p>
      <p v-if="location.accuracy">精度：约 {{ location.accuracy }}m</p>
      <p>定位来源：{{ location.source === 'browser_gps' ? '设备 GPS' : location.source === 'ip' ? '网络位置推测' : '手动选择' }}</p>
    </div>

    <!-- 天气区 -->
    <div class="env-divider"></div>

    <div v-if="weatherLoading && !env" class="env-skeleton" aria-hidden="true">
      <div class="sk-line sk-temp"></div>
      <div class="sk-line sk-meta"></div>
      <div class="sk-line sk-meta short"></div>
    </div>

    <div v-else-if="env && env.weather" class="env-weather">
      <div class="env-wx-main">
        <el-icon :size="26" class="env-wx-icon"><component :is="weatherIcon" /></el-icon>
        <div>
          <strong class="env-wx-temp">{{ env.weather.temperature }}°</strong>
          <span class="env-wx-text">{{ env.weather.weather }}</span>
        </div>
      </div>
      <div class="env-wx-meta">
        <span>降雨 {{ env.weather.precipitation_probability }}%</span>
        <span>风力 {{ env.weather.wind_power || '-' }}级</span>
        <span>湿度 {{ env.weather.humidity }}%</span>
      </div>
      <p v-if="env.advice.length" class="env-advice">
        <el-icon :size="12"><Position /></el-icon> {{ env.advice[0] }}
      </p>
      <p class="env-source">数据更新 {{ env.weather.report_time || env.updated_at?.slice(11, 16) }} · 来源：{{ env.source }}</p>
    </div>

    <div v-else class="env-weather-error">
      <p>{{ weatherError || '天气数据暂不可用' }}</p>
      <button class="env-btn" @click="loadWeather">重试</button>
    </div>

    <!-- 切换地点弹窗 -->
    <el-dialog v-model="switchVisible" title="切换地点" width="320px" append-to-body>
      <el-input
        v-model="switchKeyword"
        placeholder="输入城市或景区名称，如：萍乡市 / 武功山"
        maxlength="30"
        @keyup.enter="handleSwitch"
      />
      <template #footer>
        <el-button @click="switchVisible = false">取消</el-button>
        <el-button type="primary" :loading="switching" @click="handleSwitch">确定</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<style scoped>
.env-card {
  background: #fff;
  border-radius: 10px;
  padding: 14px;
  margin-bottom: 12px;
  border: 1px solid #f0ebe0;
}

.env-loc-row {
  display: flex;
  align-items: flex-start;
  gap: 8px;
}

.env-loc-icon {
  color: #1a7a44;
  margin-top: 2px;
  flex-shrink: 0;
}

.env-loc-text strong {
  display: block;
  font-size: 14px;
  color: #3e3232;
}

.env-loc-text span {
  display: block;
  font-size: 13px;
  color: #999;
}

.env-loc-status {
  display: block;
  font-size: 11px;
  color: #999;
  margin-top: 2px;
}

.env-actions {
  display: flex;
  gap: 6px;
  margin-top: 10px;
}

.env-btn {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  min-height: 30px;
  padding: 4px 10px;
  border: 1px solid #e8e0d5;
  border-radius: 6px;
  background: #faf8f5;
  color: #78716c;
  font-size: 12px;
  cursor: pointer;
  transition: all 0.2s;
}

.env-btn:hover {
  background: #e8f5e9;
  color: #1a7a44;
  border-color: #c8e6d0;
}

.env-detail {
  margin-top: 8px;
  padding: 8px 10px;
  background: #faf8f5;
  border-radius: 6px;
  font-size: 11px;
  color: #78716c;
}

.env-detail p {
  margin: 2px 0;
}

.env-divider {
  height: 1px;
  background: #f5f2ed;
  margin: 12px 0;
}

/* 骨架屏：固定高度防布局跳动 */
.env-skeleton .sk-line {
  border-radius: 4px;
  background: linear-gradient(90deg, #f0ebe0 25%, #f8f5f0 50%, #f0ebe0 75%);
  background-size: 200% 100%;
  animation: env-shimmer 1.4s ease infinite;
}

.env-skeleton .sk-temp { height: 34px; width: 60%; margin-bottom: 10px; }
.env-skeleton .sk-meta { height: 14px; margin-bottom: 8px; }
.env-skeleton .sk-meta.short { width: 70%; }

@keyframes env-shimmer {
  0% { background-position: 200% 0; }
  100% { background-position: -200% 0; }
}

.env-wx-main {
  display: flex;
  align-items: center;
  gap: 10px;
}

.env-wx-icon { color: #e6a23c; }

.env-wx-temp {
  font-size: 24px;
  font-weight: 800;
  color: #3e3232;
  margin-right: 6px;
}

.env-wx-text {
  font-size: 14px;
  color: #78716c;
  font-weight: 600;
}

.env-wx-meta {
  display: flex;
  gap: 10px;
  margin-top: 8px;
  font-size: 12px;
  color: #78716c;
}

.env-advice {
  display: flex;
  align-items: flex-start;
  gap: 4px;
  margin: 8px 0 0;
  padding: 6px 8px;
  background: #fef9ec;
  border-radius: 6px;
  font-size: 12px;
  color: #b07a1f;
}

.env-advice .el-icon { margin-top: 2px; flex-shrink: 0; }

.env-source {
  margin: 8px 0 0;
  font-size: 11px;
  color: #bbb;
}

.env-weather-error {
  font-size: 12px;
  color: #999;
}

.env-weather-error p { margin: 0 0 8px; }

@media (prefers-reduced-motion: reduce) {
  .env-skeleton .sk-line { animation: none; }
  .env-btn { transition: none; }
}
</style>
