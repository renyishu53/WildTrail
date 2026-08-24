<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import {
  Sunny, Cloudy, MostlyCloudy, Lightning, Pouring, Drizzling,
  InfoFilled, Warning, Link as LinkIcon,
} from '@element-plus/icons-vue'
import { getWeatherBundle } from '../api/modules/weather'
import type { EnvBundle } from '../api/modules/weather'

const props = defineProps<{
  /** 路线目的地（region 字段），天气查询地点 */
  region: string
  /** 景区名（用于合并景区公告/状态），可省略 */
  scenic?: string
}>()

const bundle = ref<EnvBundle | null>(null)
const loading = ref(false)
const errorMsg = ref('')

const weekLabel = ['周日', '周一', '周二', '周三', '周四', '周五', '周六']

function dayLabel(date: string | null, week: string | null, idx: number) {
  if (idx === 0) return '今天'
  if (idx === 1) return '明天'
  if (idx === 2) return '后天'
  if (week && /^\d$/.test(week)) return weekLabel[Number(week)]
  return date || ''
}

function iconFor(text: string | null) {
  const t = text || ''
  if (t.includes('雷')) return Lightning
  if (t.includes('暴雨') || t.includes('大雨')) return Pouring
  if (t.includes('雨')) return Drizzling
  if (t === '晴') return Sunny
  if (t === '多云') return Cloudy
  return MostlyCloudy
}

async function load() {
  if (!props.region) return
  loading.value = true
  errorMsg.value = ''
  try {
    const res = await getWeatherBundle(props.region, props.scenic)
    bundle.value = res.data.data
  } catch (e) {
    bundle.value = null
    errorMsg.value = (e as Error).message || '环境信息暂不可用'
  } finally {
    loading.value = false
  }
}

function openAmap() {
  const loc = bundle.value?.location
  if (!loc?.longitude) return
  window.open(
    `https://uri.amap.com/marker?position=${loc.longitude},${loc.latitude}&name=${encodeURIComponent(props.scenic || props.region)}`,
    '_blank',
    'noopener',
  )
}

const hasCoords = computed(() => bundle.value?.location?.longitude != null)

watch(() => [props.region, props.scenic], load)
onMounted(load)
</script>

<template>
  <el-card class="env-dest-card" shadow="never">
    <template #header>
      <h3 class="env-dest-title">
        <el-icon><InfoFilled /></el-icon> 出发前环境
        <span class="env-dest-place">目的地：{{ region }}</span>
      </h3>
    </template>

    <!-- 骨架屏：固定高度防跳动 -->
    <div v-if="loading && !bundle" class="env-dest-skeleton" aria-hidden="true">
      <div class="sk-row" v-for="i in 4" :key="i"></div>
    </div>

    <div v-else-if="bundle && bundle.weather" class="env-dest-body">
      <div class="env-dest-grid">
        <div class="env-dest-item">
          <span class="env-dest-label">当前天气</span>
          <strong>
            <el-icon class="env-dest-wx-icon"><component :is="iconFor(bundle.weather.weather)" /></el-icon>
            {{ bundle.weather.temperature }}° {{ bundle.weather.weather }}
          </strong>
        </div>
        <div v-if="bundle.forecast[1]" class="env-dest-item">
          <span class="env-dest-label">明日</span>
          <strong>{{ bundle.forecast[1].night_temp }}° - {{ bundle.forecast[1].day_temp }}°</strong>
        </div>
        <div class="env-dest-item">
          <span class="env-dest-label">降雨概率</span>
          <strong>{{ bundle.weather.precipitation_probability }}%</strong>
        </div>
        <div class="env-dest-item">
          <span class="env-dest-label">风力</span>
          <strong>{{ bundle.weather.wind_direction || '' }} {{ bundle.weather.wind_power || '-' }}级</strong>
        </div>
        <div v-if="bundle.scenic" class="env-dest-item">
          <span class="env-dest-label">景区状态</span>
          <strong class="env-dest-ok">{{ bundle.scenic.status }}</strong>
        </div>
        <div class="env-dest-item">
          <span class="env-dest-label">数据更新</span>
          <strong>{{ (bundle.weather.report_time || bundle.updated_at).replace('T', ' ').slice(0, 16) }}</strong>
        </div>
      </div>

      <!-- 3天预报 -->
      <div v-if="bundle.forecast.length" class="env-dest-forecast">
        <div v-for="(fc, idx) in bundle.forecast" :key="fc.date || idx" class="env-dest-fc-item">
          <span class="fc-day">{{ dayLabel(fc.date, fc.week, idx) }}</span>
          <el-icon class="fc-icon"><component :is="iconFor(fc.day_weather)" /></el-icon>
          <strong class="fc-temp">{{ fc.day_temp }}°/{{ fc.night_temp }}°</strong>
          <span class="fc-rain">{{ fc.day_weather }} 降雨 {{ fc.precipitation_probability }}%</span>
        </div>
      </div>

      <!-- 户外建议（后端规则生成） -->
      <div v-if="bundle.advice.length" class="env-dest-advice">
        <p v-for="tip in bundle.advice" :key="tip">
          <el-icon :size="13"><Warning /></el-icon> {{ tip }}
        </p>
      </div>

      <!-- 景区公告 -->
      <div v-if="bundle.scenic && bundle.scenic.notices.length" class="env-dest-notice">
        <p v-for="n in bundle.scenic.notices" :key="n">{{ n }}</p>
        <small>公告数据 {{ bundle.scenic.data_time }} · {{ bundle.scenic.official_channel }}</small>
      </div>

      <div class="env-dest-footer">
        <span class="env-dest-source">来源：{{ bundle.source }}</span>
        <button v-if="hasCoords" class="env-dest-map-btn" @click="openAmap">
          <el-icon :size="13"><LinkIcon /></el-icon> 打开地图
        </button>
      </div>
    </div>

    <div v-else class="env-dest-error">
      <p>{{ errorMsg || '目的地环境信息暂不可用' }}</p>
      <el-button size="small" @click="load">重试</el-button>
    </div>
  </el-card>
</template>

<style scoped>
.env-dest-card {
  border-radius: 8px;
  border: 1px solid #c8e6d0;
  background: #fbfefb;
}

.env-dest-title {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 15px;
  font-weight: 700;
  color: #1a7a44;
  margin: 0;
}

.env-dest-title .el-icon { color: #1a7a44; }

.env-dest-place {
  margin-left: auto;
  font-size: 12px;
  font-weight: 500;
  color: #78716c;
}

/* 骨架屏 */
.env-dest-skeleton .sk-row {
  height: 18px;
  border-radius: 4px;
  margin-bottom: 12px;
  background: linear-gradient(90deg, #eef0ea 25%, #f7f9f5 50%, #eef0ea 75%);
  background-size: 200% 100%;
  animation: dest-shimmer 1.4s ease infinite;
}

@keyframes dest-shimmer {
  0% { background-position: 200% 0; }
  100% { background-position: -200% 0; }
}

.env-dest-grid {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 10px 16px;
}

.env-dest-item .env-dest-label {
  display: block;
  font-size: 12px;
  color: #999;
  margin-bottom: 2px;
}

.env-dest-item strong {
  display: flex;
  align-items: center;
  gap: 4px;
  font-size: 14px;
  color: #3e3232;
}

.env-dest-wx-icon { color: #e6a23c; }
.env-dest-ok { color: #1a7a44; }

.env-dest-forecast {
  display: flex;
  gap: 10px;
  margin-top: 14px;
}

.env-dest-fc-item {
  flex: 1;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 4px;
  padding: 10px 6px;
  background: #fff;
  border: 1px solid #f0ebe0;
  border-radius: 8px;
  font-size: 12px;
  color: #78716c;
}

.fc-day { font-weight: 600; color: #3e3232; }
.fc-icon { font-size: 18px; color: #e6a23c; }
.fc-temp { font-size: 13px; color: #3e3232; }
.fc-rain { font-size: 11px; color: #999; }

.env-dest-advice {
  margin-top: 12px;
  padding: 8px 12px;
  background: #fef9ec;
  border-radius: 6px;
}

.env-dest-advice p {
  display: flex;
  align-items: flex-start;
  gap: 6px;
  margin: 4px 0;
  font-size: 13px;
  color: #b07a1f;
}

.env-dest-advice .el-icon { margin-top: 2px; flex-shrink: 0; }

.env-dest-notice {
  margin-top: 10px;
  padding: 8px 12px;
  background: #f5f2ed;
  border-radius: 6px;
  font-size: 12px;
  color: #78716c;
}

.env-dest-notice p { margin: 4px 0; }
.env-dest-notice small { color: #bbb; }

.env-dest-footer {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-top: 12px;
}

.env-dest-source { font-size: 11px; color: #bbb; }

.env-dest-map-btn {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  min-height: 32px;
  padding: 5px 12px;
  border: 1px solid #c8e6d0;
  border-radius: 6px;
  background: #e8f5e9;
  color: #1a7a44;
  font-size: 12px;
  cursor: pointer;
  transition: all 0.2s;
}

.env-dest-map-btn:hover { background: #d8eede; }

.env-dest-error {
  font-size: 13px;
  color: #999;
}

.env-dest-error p { margin: 0 0 8px; }

@media (max-width: 768px) {
  .env-dest-grid { grid-template-columns: repeat(2, 1fr); }
  .env-dest-forecast { overflow-x: auto; }
  .env-dest-fc-item { min-width: 100px; }
}

@media (prefers-reduced-motion: reduce) {
  .env-dest-skeleton .sk-row { animation: none; }
}
</style>
