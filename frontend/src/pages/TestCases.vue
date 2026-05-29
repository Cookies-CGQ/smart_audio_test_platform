<template>
  <div class="split-grid wide-left">
    <div class="panel-section">
      <div class="detail-title">
        <div>
          <h2>{{ editingId ? '编辑测试用例' : '创建测试用例' }}</h2>
          <p class="muted">{{ editingId ? '修改后保存，右侧列表会同步更新。' : '创建后可在右侧点击任一用例重新载入全部参数。' }}</p>
        </div>
        <button v-if="editingId" class="secondary-btn" @click="resetForm">取消编辑</button>
      </div>
      <div class="form-grid">
        <label>用例名称<input v-model="form.name" /></label>
        <label>音频文件
          <select v-model="form.audio_file_id">
            <option :value="null">不绑定音频</option>
            <option v-for="audio in audioFiles" :key="audio.id" :value="audio.id">{{ audio.filename }}</option>
          </select>
        </label>
        <label>判定方式
          <select v-model="form.judge_mode">
            <option value="serial_keyword">串口关键字</option>
            <option value="kws_rate">KWS 唤醒率</option>
            <option value="manual">人工确认</option>
            <option value="record_only">仅记录</option>
          </select>
        </label>
        <label>匹配规则
          <select v-model="form.match_rule">
            <option value="contains">包含</option>
            <option value="all">全部包含</option>
            <option value="any">任意包含</option>
            <option value="regex">正则</option>
          </select>
        </label>
        <label>距离<input v-model="form.distance" placeholder="例如 1m" /></label>
        <label>角度<input v-model="form.angle" placeholder="例如 30°" /></label>
        <label>期望关键字<input v-model="form.expected_keywords" placeholder="多个关键字可用逗号或换行分隔" /></label>
        <label>失败关键字<input v-model="form.fail_keywords" /></label>
        <label>超时时间<input v-model.number="form.timeout_sec" /></label>
        <label v-if="form.judge_mode === 'kws_rate'">测试轮数<input v-model.number="form.trial_count" /></label>
        <label v-if="form.judge_mode === 'kws_rate'">测试目标
          <select v-model="form.kws_expectation">
            <option value="wake">应被唤醒</option>
            <option value="no_wake">不应唤醒</option>
          </select>
        </label>
        <label v-if="form.judge_mode === 'kws_rate'">通过阈值 (%)<input v-model.number="form.pass_threshold_pct" /></label>
        <label v-if="form.judge_mode === 'kws_rate' && form.kws_expectation === 'no_wake'">最大误唤醒率 (%)<input v-model.number="form.max_false_accept_rate_pct" /></label>
        <label v-if="form.judge_mode === 'kws_rate'">轮次间隔 (s)<input v-model.number="form.inter_trial_gap_sec" /></label>
        <label v-if="form.judge_mode === 'kws_rate'">单轮判定窗口 (s)<input v-model.number="form.judge_window_sec" /></label>
        <label>失败后动作
          <select v-model="form.fail_action"><option value="continue">继续执行</option><option value="stop">停止测试</option></select>
        </label>
        <label>播放次数<input v-model.number="form.play_count" /></label>
        <label>播放音量<input v-model.number="form.play_volume" /></label>
        <label>播放前等待<input v-model.number="form.pre_delay_sec" /></label>
        <label>播放后等待<input v-model.number="form.post_delay_sec" /></label>
        <label>录音时长<input v-model.number="form.record_duration_sec" /></label>
        <label>录音模式
          <select v-model="form.record_mode">
            <option value="before_play">播放前开始录音</option>
            <option value="simultaneous">播放和录音同时开始</option>
          </select>
        </label>
      </div>
      <label>描述<textarea v-model="form.description"></textarea></label>
      <label class="check-line"><input type="checkbox" v-model="form.require_audio" /> 必须绑定并播放音频（KWS 用例推荐开启）</label>
      <label class="check-line"><input type="checkbox" v-model="form.require_position_confirm" /> 用例前需要人工确认距离 / 角度</label>
      <label class="check-line"><input type="checkbox" v-model="form.record_enabled" /> 开启录音</label>
      <div class="button-row">
        <button class="primary-btn" @click="saveCase">{{ editingId ? '保存修改' : '保存用例' }}</button>
        <button v-if="editingId" class="danger-btn" @click="removeCurrent">删除用例</button>
      </div>
      <p v-if="message" class="success-text">{{ message }}</p>
      <p v-if="error" class="error-text">{{ error }}</p>
    </div>
    <div class="panel-section">
      <h2>用例列表</h2>
      <div
        v-for="item in cases"
        :key="item.id"
        :class="['list-row selectable', editingId === item.id ? 'active-row' : '']"
        @click="selectCase(item)"
      >
        <div>
          <strong>{{ item.name }}</strong>
          <p>{{ describeJudge(item) }} · {{ item.distance || '-' }} · {{ item.angle || '-' }} · {{ item.require_audio ? '必须播放音频' : '可无音频' }}</p>
        </div>
        <span class="badge">{{ item.expected_keywords || '无关键字' }}</span>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import { apiFetch } from '../api/client'

type Case = {
  id: number
  name: string
  description?: string | null
  audio_file_id?: number | null
  play_count: number
  play_volume: number
  pre_delay_sec: number
  post_delay_sec: number
  record_enabled: boolean
  record_duration_sec: number
  record_mode: string
  require_audio?: boolean
  distance?: string | null
  angle?: string | null
  require_position_confirm: boolean
  judge_mode: string
  expected_keywords?: string | null
  fail_keywords?: string | null
  match_rule: string
  timeout_sec: number
  trial_count: number
  kws_expectation: string
  pass_threshold_pct: number
  max_false_accept_rate_pct: number
  inter_trial_gap_sec: number
  judge_window_sec: number
  fail_action: string
}
type Audio = { id: number; filename: string }
const cases = ref<Case[]>([])
const audioFiles = ref<Audio[]>([])
const message = ref('')
const error = ref('')
const editingId = ref<number | null>(null)

const defaultForm = () => ({
  name: '', description: '', audio_file_id: null as number | null,
  play_count: 1, play_volume: 80, pre_delay_sec: 0, post_delay_sec: 5,
  record_enabled: false, record_duration_sec: 5, record_mode: 'before_play', require_audio: true,
  distance: '', angle: '', require_position_confirm: false,
  judge_mode: 'serial_keyword', expected_keywords: '', fail_keywords: '',
  match_rule: 'contains', timeout_sec: 5,
  trial_count: 20, kws_expectation: 'wake', pass_threshold_pct: 90, max_false_accept_rate_pct: 5, inter_trial_gap_sec: 1, judge_window_sec: 3,
  fail_action: 'continue',
})
const form = reactive(defaultForm())

function resetForm() {
  Object.assign(form, defaultForm())
  editingId.value = null
  message.value = ''
  error.value = ''
}

function applyCaseToForm(item: Case) {
  Object.assign(form, {
    name: item.name,
    description: item.description || '',
    audio_file_id: item.audio_file_id ?? null,
    play_count: item.play_count,
    play_volume: item.play_volume,
    pre_delay_sec: item.pre_delay_sec,
    post_delay_sec: item.post_delay_sec,
    record_enabled: item.record_enabled,
    record_duration_sec: item.record_duration_sec,
    record_mode: item.record_mode,
    require_audio: item.require_audio ?? true,
    distance: item.distance || '',
    angle: item.angle || '',
    require_position_confirm: item.require_position_confirm,
    judge_mode: item.judge_mode,
    expected_keywords: item.expected_keywords || '',
    fail_keywords: item.fail_keywords || '',
    match_rule: item.match_rule,
    timeout_sec: item.timeout_sec,
    trial_count: item.trial_count,
    kws_expectation: item.kws_expectation,
    pass_threshold_pct: item.pass_threshold_pct,
    max_false_accept_rate_pct: item.max_false_accept_rate_pct,
    inter_trial_gap_sec: item.inter_trial_gap_sec,
    judge_window_sec: item.judge_window_sec,
    fail_action: item.fail_action,
  })
}

function selectCase(item: Case) {
  editingId.value = item.id
  applyCaseToForm(item)
  message.value = `已载入用例「${item.name}」`
  error.value = ''
}

function describeJudge(item: Case) {
  if (item.judge_mode === 'kws_rate') {
    const target = item.kws_expectation === 'no_wake' ? '防误唤醒' : '唤醒率'
    const threshold = item.kws_expectation === 'no_wake' ? `误唤醒<=${item.max_false_accept_rate_pct}%` : `${item.pass_threshold_pct}%`
    return `KWS ${target} ${item.trial_count} 轮 / ${threshold}`
  }
  if (item.judge_mode === 'serial_keyword') return '串口关键字'
  if (item.judge_mode === 'manual') return '人工确认'
  if (item.judge_mode === 'record_only') return '仅记录'
  return item.judge_mode
}

async function load() {
  cases.value = await apiFetch<Case[]>('/api/test-cases')
  audioFiles.value = await apiFetch<Audio[]>('/api/audio')
}

async function saveCase() {
  message.value = ''
  error.value = ''
  try {
    if (editingId.value) {
      await apiFetch(`/api/test-cases/${editingId.value}`, { method: 'PUT', body: JSON.stringify(form) })
      message.value = '用例已更新'
    } else {
      await apiFetch('/api/test-cases', { method: 'POST', body: JSON.stringify(form) })
      message.value = '用例已保存'
    }
    await load()
    if (editingId.value) {
      const updated = cases.value.find(item => item.id === editingId.value)
      if (updated) applyCaseToForm(updated)
    } else {
      resetForm()
      message.value = '用例已保存'
    }
  } catch (e) {
    error.value = e instanceof Error ? e.message : '保存失败'
  }
}

async function removeCurrent() {
  if (!editingId.value) return
  const current = cases.value.find(item => item.id === editingId.value)
  if (!current) return
  message.value = ''
  error.value = ''
  if (!confirm(`确认删除测试用例「${current.name}」？`)) return
  try {
    await apiFetch(`/api/test-cases/${editingId.value}`, { method: 'DELETE' })
    await load()
    resetForm()
    message.value = '用例已删除'
  } catch (e) {
    error.value = e instanceof Error ? e.message : '删除失败'
  }
}

onMounted(async () => {
  await load()
})
</script>
