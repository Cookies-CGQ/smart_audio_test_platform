<template>
  <div class="panel-section">
    <h2>音频文件管理</h2>
    <div class="upload-box">
      <input type="file" accept="audio/*" @change="upload" />
      <span>支持 wav / mp3 / flac 等格式，优先使用 16-bit PCM wav。</span>
    </div>
    <p v-if="message" class="success-text">{{ message }}</p>
    <p v-if="error" class="error-text">{{ error }}</p>
    <div v-if="!files.length" class="empty-state">
      <div>
        <strong>还没有上传音频文件</strong>
        <p>上传后会在这里显示波形图、基础参数和在线播放信息。</p>
      </div>
    </div>
    <div v-for="item in files" :key="item.id" class="audio-file-card">
      <div class="audio-file-main">
        <div class="audio-file-header">
          <div>
            <strong>{{ item.filename }}</strong>
            <p>{{ item.sample_rate || '-' }} Hz · {{ item.channels || '-' }} ch · {{ formatDuration(item.duration_sec) }}</p>
          </div>
          <div class="button-row compact">
            <span class="badge">{{ item.format || 'AUDIO' }}</span>
            <button class="mini-btn" @click="download(item)">下载</button>
            <button class="danger-btn" @click="remove(item)">删除</button>
          </div>
        </div>

        <div class="audio-player-bar">
          <button class="player-btn" :disabled="loadingAudioIds[item.id]" @click="togglePlayback(item)">
            {{ activeAudioId === item.id && isPlaying ? '暂停' : '播放' }}
          </button>
          <div class="player-time-group">
            <strong>{{ formatClock(currentTimes[item.id] || 0) }}</strong>
            <span>/ {{ formatClock(totalDuration(item)) }}</span>
          </div>
          <span v-if="loadingAudioIds[item.id]" class="player-status">音频加载中...</span>
        </div>

        <div
          class="waveform-panel interactive"
          :class="{ loading: loadingWaveformIds[item.id] }"
          @click="seekFromWaveform(item, $event)"
        >
          <div
            v-if="totalDuration(item) > 0"
            class="waveform-progress"
            :style="{ width: `${progressPercent(item.id)}%` }"
          />
          <div
            v-if="totalDuration(item) > 0"
            class="waveform-cursor"
            :style="{ left: `${progressPercent(item.id)}%` }"
          />
          <svg
            v-if="waveformPaths[item.id]"
            class="waveform-svg"
            viewBox="0 0 100 100"
            preserveAspectRatio="none"
            aria-hidden="true"
          >
            <path :d="waveformPaths[item.id]" class="waveform-area" />
          </svg>
          <div v-else class="waveform-empty">暂时无法解析波形</div>
          <div class="waveform-scale">
            <span>0:00</span>
            <span>{{ formatClock(totalDuration(item) / 2) }}</span>
            <span>{{ formatClock(totalDuration(item)) }}</span>
          </div>
        </div>

        <div class="audio-meta-grid">
          <div>
            <span>时长</span>
            <strong>{{ formatDuration(item.duration_sec) }}</strong>
          </div>
          <div>
            <span>采样率</span>
            <strong>{{ item.sample_rate ? `${item.sample_rate} Hz` : '-' }}</strong>
          </div>
          <div>
            <span>声道</span>
            <strong>{{ item.channels ? `${item.channels} ch` : '-' }}</strong>
          </div>
          <div>
            <span>编码</span>
            <strong>{{ waveformMeta[item.id]?.subtype || item.format || '-' }}</strong>
          </div>
          <div>
            <span>帧数</span>
            <strong>{{ formatFrames(waveformMeta[item.id]?.frames) }}</strong>
          </div>
          <div>
            <span>文件大小</span>
            <strong>{{ formatBytes(waveformMeta[item.id]?.file_size_bytes) }}</strong>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { onMounted, onUnmounted, ref } from 'vue'
import { API_BASE, apiFetch, downloadFile } from '../api/client'

type AudioFile = { id: number; filename: string; sample_rate?: number; channels?: number; duration_sec?: number; format?: string }
type AudioWaveform = {
  id: number
  filename: string
  duration_sec?: number
  sample_rate?: number
  channels?: number
  format?: string
  subtype?: string
  frames?: number
  file_size_bytes?: number
  peaks: number[]
}

const files = ref<AudioFile[]>([])
const waveformMeta = ref<Record<number, AudioWaveform>>({})
const waveformPaths = ref<Record<number, string>>({})
const loadingWaveformIds = ref<Record<number, boolean>>({})
const loadingAudioIds = ref<Record<number, boolean>>({})
const audioUrls = ref<Record<number, string>>({})
const currentTimes = ref<Record<number, number>>({})
const activeAudioId = ref<number | null>(null)
const isPlaying = ref(false)
const message = ref('')
const error = ref('')
const audio = new Audio()

audio.preload = 'auto'

function formatDuration(v?: number) {
  return v || v === 0 ? `${v.toFixed(2)}s` : '-'
}

function formatClock(v?: number) {
  if (!v && v !== 0) return '--:--'
  const total = Math.max(0, Math.floor(v))
  const min = Math.floor(total / 60)
  const sec = total % 60
  return `${min}:${sec.toString().padStart(2, '0')}`
}

function formatBytes(v?: number) {
  if (!v && v !== 0) return '-'
  if (v < 1024) return `${v} B`
  if (v < 1024 * 1024) return `${(v / 1024).toFixed(1)} KB`
  return `${(v / (1024 * 1024)).toFixed(2)} MB`
}

function formatFrames(v?: number) {
  if (!v && v !== 0) return '-'
  return new Intl.NumberFormat('zh-CN').format(v)
}

function totalDuration(item: AudioFile) {
  return waveformMeta.value[item.id]?.duration_sec || item.duration_sec || 0
}

function progressPercent(audioId: number) {
  const item = files.value.find((entry) => entry.id === audioId)
  if (!item) return 0
  const duration = totalDuration(item)
  if (!duration) return 0
  return Math.max(0, Math.min(100, ((currentTimes.value[audioId] || 0) / duration) * 100))
}

function buildWaveformPath(peaks: number[]) {
  if (!peaks.length) return ''
  const top: string[] = []
  const bottom: string[] = []
  const step = peaks.length > 1 ? 100 / (peaks.length - 1) : 100
  peaks.forEach((peak, index) => {
    const x = index * step
    const amp = Math.max(1.5, peak * 42)
    top.push(`${x.toFixed(2)} ${(50 - amp).toFixed(2)}`)
    bottom.unshift(`${x.toFixed(2)} ${(50 + amp).toFixed(2)}`)
  })
  return `M ${top[0]} L ${top.slice(1).join(' L ')} L ${bottom.join(' L ')} Z`
}

async function loadWaveform(item: AudioFile) {
  loadingWaveformIds.value[item.id] = true
  try {
    const detail = await apiFetch<AudioWaveform>(`/api/audio/${item.id}/waveform`)
    waveformMeta.value[item.id] = detail
    waveformPaths.value[item.id] = buildWaveformPath(detail.peaks || [])
  } catch {
    waveformPaths.value[item.id] = ''
  } finally {
    delete loadingWaveformIds.value[item.id]
  }
}

async function load() {
  files.value = await apiFetch<AudioFile[]>('/api/audio')
  waveformMeta.value = {}
  waveformPaths.value = {}
  loadingWaveformIds.value = {}
  await Promise.all(files.value.map((item) => loadWaveform(item)))
}

async function upload(e: Event) {
  message.value = ''
  error.value = ''
  const input = e.target as HTMLInputElement
  const file = input.files?.[0]
  if (!file) return
  const form = new FormData()
  form.append('file', file)
  const token = localStorage.getItem('access_token')
  const res = await fetch(`${API_BASE}/api/audio/upload`, {
    method: 'POST',
    headers: token ? { Authorization: `Bearer ${token}` } : {},
    body: form,
  })
  if (!res.ok) {
    error.value = '上传失败'
    return
  }
  input.value = ''
  message.value = '音频文件已上传'
  await load()
}

function download(item: AudioFile) {
  downloadFile(`/api/audio/${item.id}/download`, item.filename)
}

async function ensureAudioUrl(item: AudioFile) {
  if (audioUrls.value[item.id]) return audioUrls.value[item.id]
  loadingAudioIds.value[item.id] = true
  try {
    const token = localStorage.getItem('access_token')
    const headers = new Headers()
    if (token) headers.set('Authorization', `Bearer ${token}`)
    const res = await fetch(`${API_BASE}/api/audio/${item.id}/download`, { headers })
    if (!res.ok) throw new Error('音频加载失败')
    const blob = await res.blob()
    const url = URL.createObjectURL(blob)
    audioUrls.value[item.id] = url
    return url
  } finally {
    delete loadingAudioIds.value[item.id]
  }
}

async function togglePlayback(item: AudioFile) {
  error.value = ''
  if (activeAudioId.value === item.id && isPlaying.value) {
    audio.pause()
    return
  }
  try {
    const src = await ensureAudioUrl(item)
    if (activeAudioId.value !== item.id || audio.src !== src) {
      audio.src = src
      activeAudioId.value = item.id
    }
    await audio.play()
  } catch (e) {
    error.value = e instanceof Error ? e.message : '音频播放失败'
  }
}

function seekFromWaveform(item: AudioFile, event: MouseEvent) {
  const duration = totalDuration(item)
  if (!duration) return
  const target = event.currentTarget as HTMLDivElement
  const rect = target.getBoundingClientRect()
  const ratio = Math.max(0, Math.min(1, (event.clientX - rect.left) / rect.width))
  currentTimes.value[item.id] = duration * ratio
  if (activeAudioId.value === item.id) {
    audio.currentTime = duration * ratio
  }
}

async function remove(item: AudioFile) {
  message.value = ''
  error.value = ''
  if (!confirm(`确认删除音频文件「${item.filename}」？`)) return
  try {
    if (activeAudioId.value === item.id) {
      audio.pause()
      audio.removeAttribute('src')
      audio.load()
      activeAudioId.value = null
      isPlaying.value = false
    }
    if (audioUrls.value[item.id]) {
      URL.revokeObjectURL(audioUrls.value[item.id])
      delete audioUrls.value[item.id]
    }
    delete currentTimes.value[item.id]
    await apiFetch(`/api/audio/${item.id}`, { method: 'DELETE' })
    message.value = '音频文件已删除'
    await load()
  } catch (e) {
    error.value = e instanceof Error ? e.message : '删除失败'
  }
}

audio.addEventListener('play', () => {
  isPlaying.value = true
})

audio.addEventListener('pause', () => {
  isPlaying.value = false
})

audio.addEventListener('timeupdate', () => {
  if (activeAudioId.value == null) return
  currentTimes.value[activeAudioId.value] = audio.currentTime
})

audio.addEventListener('loadedmetadata', () => {
  if (activeAudioId.value == null) return
  currentTimes.value[activeAudioId.value] = audio.currentTime
})

audio.addEventListener('ended', () => {
  if (activeAudioId.value == null) return
  const currentItem = files.value.find((item) => item.id === activeAudioId.value)
  currentTimes.value[activeAudioId.value] = currentItem ? totalDuration(currentItem) : 0
  isPlaying.value = false
})

onMounted(load)

onUnmounted(() => {
  audio.pause()
  audio.removeAttribute('src')
  audio.load()
  Object.values(audioUrls.value).forEach((url) => URL.revokeObjectURL(url))
})
</script>
