import { readonly, ref } from 'vue'
import { getIpLocation, resolveLocation, reverseGeocode } from '../api/modules/weather'
import type { EnvLocation } from '../api/modules/weather'

export type LocationStatus = 'idle' | 'locating' | 'located' | 'denied' | 'failed' | 'manual' | 'ip'

const LS_MANUAL = 'shanye:env:manual'

function loadSaved(): EnvLocation | null {
  try {
    const raw = localStorage.getItem(LS_MANUAL)
    return raw ? (JSON.parse(raw) as EnvLocation) : null
  } catch {
    return null
  }
}

// 模块级单例状态：侧边栏、天气卡等共享同一份定位结果（会话级缓存）
const location = ref<EnvLocation | null>(loadSaved())
const status = ref<LocationStatus>(location.value ? 'manual' : 'idle')
const updatedAt = ref<number | null>(location.value ? Date.now() : null)
const errorMsg = ref('')

let ipTried = false

export function useLocation() {
  /** 第一级：浏览器 GPS -> 后端逆地理编码 */
  function locateWithGps() {
    if (!('geolocation' in navigator)) {
      status.value = 'failed'
      errorMsg.value = '当前浏览器不支持定位，可手动选择城市'
      return
    }
    status.value = 'locating'
    errorMsg.value = ''
    navigator.geolocation.getCurrentPosition(
      async (pos) => {
        const { longitude, latitude, accuracy } = pos.coords
        try {
          const res = await reverseGeocode(longitude, latitude)
          location.value = { ...res.data.data, accuracy: Math.round(accuracy || 0), source: 'browser_gps' }
          status.value = 'located'
          updatedAt.value = Date.now()
        } catch {
          status.value = 'failed'
          errorMsg.value = '定位成功但地址解析失败，请重试或手动选择'
        }
      },
      (err) => {
        if (err.code === err.PERMISSION_DENIED) {
          status.value = 'denied'
          errorMsg.value = '未获得定位权限，可手动选择城市或景区地点'
        } else {
          status.value = 'failed'
          errorMsg.value = '暂时无法获取当前位置，请检查网络或手动选择'
        }
      },
      { enableHighAccuracy: false, timeout: 8000, maximumAge: 300000 },
    )
  }

  /** 第二级：用户手动选择城市/景区（长期可用，不依赖定位权限） */
  async function setManual(keyword: string) {
    const res = await resolveLocation(keyword)
    location.value = res.data.data
    status.value = 'manual'
    updatedAt.value = Date.now()
    try {
      localStorage.setItem(LS_MANUAL, JSON.stringify(res.data.data))
    } catch {
      // 忽略存储异常（隐私模式等）
    }
  }

  /** 第三级：IP 粗略定位 */
  async function locateByIp() {
    const res = await getIpLocation()
    location.value = res.data.data
    status.value = 'ip'
    updatedAt.value = Date.now()
  }

  /** 初始化：已有手动选择不重复定位；否则自动 IP 降级（不主动弹定位授权） */
  async function init() {
    if (location.value || ipTried) return
    ipTried = true
    try {
      await locateByIp()
    } catch {
      status.value = 'idle'
    }
  }

  return {
    location: readonly(location),
    status: readonly(status),
    updatedAt: readonly(updatedAt),
    errorMsg: readonly(errorMsg),
    locateWithGps,
    setManual,
    locateByIp,
    init,
  }
}
