<template>
  <div>
    <div class="execute-guide-card">
      <div>
        <div class="eyebrow">RUN KWS TEST</div>
        <h2>执行前按 4 步确认</h2>
        <p>先录入 SN 和摆放条件，再选择“测试计划”或“临时用例”，最后选择日志来源和音频设备。测试用例是最小执行单元，测试计划是一组用例的执行编排。</p>
      </div>
      <div class="execute-steps">
        <span>1 基本信息</span>
        <span>2 选择用例</span>
        <span>3 日志与设备</span>
        <span>4 开始执行</span>
      </div>
    </div>

    <div class="split-grid wide-left">
      <div class="panel-section guided-form-panel">
        <div class="form-step-section">
          <div class="form-step-title">
            <span>1</span>
            <div>
              <h3>输入本轮测试信息</h3>
              <p>这些信息会写入测试记录和报告，用于后续按 SN、距离、角度追溯。</p>
            </div>
          </div>
          <div class="form-grid">
            <label>SN<input v-model="form.sn" placeholder="例如 A123456" /></label>
            <label>测试人员<input v-model="form.operator" /></label>
            <label>默认距离<input v-model="form.default_distance" placeholder="例如 1m" /></label>
            <label>默认角度<input v-model="form.default_angle" placeholder="例如 30°" /></label>
          </div>
        </div>

        <div class="form-step-section">
          <div class="form-step-title">
            <span>2</span>
            <div>
              <h3>选择本次要执行的 KWS 用例</h3>
              <p>测试用例负责定义“播放哪个音频、距离角度、是否录音、判定方式和关键字”；测试计划负责把多个用例按顺序组织起来。</p>
            </div>
          </div>

          <div class="execution-mode-toggle">
            <label :class="['choice-card', executionMode === 'plan' ? 'active' : '']">
              <input type="radio" value="plan" v-model="executionMode" />
              <strong>按测试计划执行</strong>
              <span>适合正式测试。选择一个测试计划后，可看到并勾选本次要跑的用例。</span>
            </label>
            <label :class="['choice-card', executionMode === 'cases' ? 'active' : '']">
              <input type="radio" value="cases" v-model="executionMode" />
              <strong>临时选择测试用例</strong>
              <span>适合调试。无需先组测试计划，直接选择一个或多个用例运行。</span>
            </label>
          </div>

          <div v-if="executionMode === 'plan'" class="form-grid single">
            <label>测试计划
              <select v-model.number="form.test_plan_id">
                <option :value="null">请选择测试计划</option>
                <option v-for="plan in plans" :key="plan.id" :value="plan.id">{{ plan.name }}</option>
              </select>
            </label>
          </div>

          <div v-if="executionMode === 'plan'" class="case-select-panel">
            <div class="case-select-header">
              <div>
                <strong>计划内用例</strong>
                <p>{{ planCaseRows.length ? '默认全部执行，也可以临时取消勾选。' : '选择测试计划后会显示计划内用例。' }}</p>
              </div>
              <div v-if="planCaseRows.length" class="button-row compact-row">
                <button class="mini-btn" @click="selectAllPlanCases">全选</button>
                <button class="mini-btn" @click="clearSelectedCases">清空</button>
              </div>
            </div>
            <div v-if="!planCaseRows.length" class="hint-card">没有测试计划时，请先到左侧“音频文件 → 测试用例 → 测试计划”完成配置。工作台下方有 KWS 示例可参考。</div>
            <label v-for="item in planCaseRows" :key="item.case.id" class="case-check-row">
              <input type="checkbox" :value="item.case.id" v-model="selectedCaseIds" />
              <div>
                <strong>{{ item.case.name }}</strong>
                <span>{{ describeCase(item.case) }}</span>
              </div>
            </label>
          </div>

          <div v-if="executionMode === 'cases'" class="case-select-panel">
            <div class="case-select-header">
              <div>
                <strong>可选测试用例</strong>
                <p>直接选择本次要执行的用例。执行顺序按下方列表顺序。</p>
              </div>
              <div class="button-row compact-row">
                <button class="mini-btn" @click="selectAllStandaloneCases">全选</button>
                <button class="mini-btn" @click="clearSelectedCases">清空</button>
              </div>
            </div>
            <div v-if="!allCases.length" class="hint-card">还没有测试用例，请先创建用例。测试用例是平台真正执行的最小单元。</div>
            <label v-for="item in allCases" :key="item.id" class="case-check-row">
              <input type="checkbox" :value="item.id" v-model="selectedCaseIds" />
              <div>
                <strong>{{ item.name }}</strong>
                <span>{{ describeCase(item) }}</span>
              </div>
            </label>
          </div>

          <div class="selected-case-summary">
            本次将执行 <strong>{{ selectedCaseIds.length }}</strong> 个用例
            <span v-if="executionMode === 'plan' && form.test_plan_id">，来源：测试计划</span>
            <span v-else-if="executionMode === 'cases'">，来源：临时选择</span>
          </div>
        </div>

        <div class="form-step-section">
          <div class="form-step-title">
            <span>3</span>
            <div>
              <h3>选择日志链路</h3>
              <p>正式测试推荐“串口实时获取”；调试关键字或复核历史日志时选择“导入日志文件”。</p>
            </div>
          </div>

          <div class="log-source-toggle">
            <label :class="['choice-card', form.log_source === 'serial' ? 'active' : '']">
              <input type="radio" value="serial" v-model="form.log_source" />
              <strong>串口实时获取</strong>
              <span>播放音频时同步读取 DUT 日志，适合自动判定。</span>
            </label>
            <label :class="['choice-card', form.log_source === 'imported' ? 'active' : '']">
              <input type="radio" value="imported" v-model="form.log_source" />
              <strong>导入日志文件</strong>
              <span>不打开串口，使用上传日志做关键字匹配。</span>
            </label>
          </div>

          <div class="form-grid">
            <label v-if="form.log_source === 'imported'">导入日志文件
              <input type="file" accept=".log,.txt,.csv,text/*" @change="onLogFileChange" />
            </label>
            <label>串口号
              <select v-model="form.serial_port" :disabled="form.log_source === 'imported'">
                <option value="">不使用串口</option>
                <option v-for="port in ports" :key="port.device" :value="port.device">{{ port.device }} · {{ port.description }}</option>
              </select>
            </label>
            <label>波特率<input v-model.number="form.baudrate" :disabled="form.log_source === 'imported'" /></label>
            <label>播放设备
              <select v-model="form.audio_output_device">
                <option value="">默认播放设备</option>
                <option v-for="dev in outputDevices" :key="dev.id" :value="String(dev.id)">{{ dev.id }} · {{ dev.name }}</option>
              </select>
            </label>
            <label>录音设备
              <select v-model="form.audio_input_device">
                <option value="">默认录音设备</option>
                <option v-for="dev in inputDevices" :key="dev.id" :value="String(dev.id)">{{ dev.id }} · {{ dev.name }}</option>
              </select>
            </label>
          </div>
        </div>

        <div class="form-step-section final-step">
          <div class="form-step-title">
            <span>4</span>
            <div>
              <h3>开始执行</h3>
              <p>开始后平台会按选中的用例顺序播放音频、录音、读取或导入日志，并完成判定。</p>
            </div>
          </div>
          <label>备注<textarea v-model="form.remark" placeholder="测试场景、摆放说明、样机状态等"></textarea></label>
          <div class="button-row">
            <button class="secondary-btn" @click="loadDevices">刷新设备</button>
            <button class="primary-btn" :disabled="running || importedLogMultiCaseRisk || importedLogKwsRateRisk" @click="startRun">开始测试</button>
            <button class="secondary-btn" :disabled="!currentRunId || status.state === 'PAUSED'" @click="pauseRun">暂停</button>
            <button class="secondary-btn" :disabled="!currentRunId || status.state !== 'PAUSED'" @click="resumeRun">继续</button>
            <button class="danger-btn" :disabled="!currentRunId" @click="stopRun">停止</button>
            <button class="mini-btn" :disabled="!currentRunId" @click="skipCurrent">跳过当前用例</button>
          </div>
          <p v-if="form.log_source === 'imported'" class="muted">导入日志模式：测试时不打开串口，判定引擎会使用上传的日志内容进行关键字匹配；为避免一份日志误判多条用例，当前一次只能执行 1 个用例。</p>
          <p v-if="importedLogMultiCaseRisk" class="error-text">导入日志模式当前仅支持选择 1 个用例，请减少勾选数量或切换为串口实时获取。</p>
          <p v-if="importedLogKwsRateRisk" class="error-text">KWS 唤醒率模式必须使用串口实时日志，不能用导入日志文件做多轮统计。</p>
          <p v-if="message" class="success-text">{{ message }}</p>
          <p v-if="error" class="error-text">{{ error }}</p>
        </div>

        <div v-if="positionRequest" class="action-card attention-card">
          <h3>请调整测试位置</h3>
          <p>当前用例：{{ positionRequest.case_name }}</p>
          <p>距离：<strong>{{ positionRequest.distance || '-' }}</strong>，角度：<strong>{{ positionRequest.angle || '-' }}</strong></p>
          <button class="primary-btn" @click="confirmPosition">已调整，继续测试</button>
        </div>

        <div v-if="manualRequest" class="action-card attention-card">
          <h3>人工确认判定</h3>
          <p>当前用例：{{ manualRequest.case_name }}</p>
          <label>失败原因 / 备注<textarea v-model="manualReason" placeholder="FAIL 时建议填写原因"></textarea></label>
          <div class="button-row">
            <button class="primary-btn" @click="manualJudge('PASS')">PASS</button>
            <button class="danger-btn" @click="manualJudge('FAIL')">FAIL</button>
            <button class="secondary-btn" @click="manualJudge('NEED_REVIEW')">NEED REVIEW</button>
          </div>
        </div>
      </div>

      <div class="panel-section log-panel sticky-panel">
        <h2>执行状态</h2>
        <div class="run-summary-card">
          <div><span>SN</span><strong>{{ form.sn || '-' }}</strong></div>
          <div><span>执行来源</span><strong>{{ executionMode === 'plan' ? '测试计划' : '临时用例' }}</strong></div>
          <div><span>用例数</span><strong>{{ selectedCaseIds.length }}</strong></div>
          <div><span>日志来源</span><strong>{{ form.log_source === 'serial' ? '串口实时' : '导入日志' }}</strong></div>
          <div><span>距离 / 角度</span><strong>{{ form.default_distance || '-' }} / {{ form.default_angle || '-' }}</strong></div>
        </div>
        <div class="status-grid">
          <div><span>任务</span><strong>{{ currentRunId ? '#' + currentRunId : '-' }}</strong></div>
          <div><span>状态</span><strong>{{ status.state || '-' }}</strong></div>
          <div><span>当前用例</span><strong>{{ status.case_name || '-' }}</strong></div>
          <div><span>进度</span><strong>{{ progressText }}</strong></div>
          <div><span>距离</span><strong>{{ status.distance || '-' }}</strong></div>
          <div><span>角度</span><strong>{{ status.angle || '-' }}</strong></div>
        </div>
        <h3>实时串口 / 运行日志</h3>
        <div class="terminal">
          <div v-for="(line, idx) in logs" :key="idx">{{ line }}</div>
          <div v-if="!logs.length" class="terminal-muted">等待测试日志...</div>
        </div>
        <h3>用例结果</h3>
        <div v-for="item in caseEvents" :key="item.key" class="result-line">
          <span>{{ item.case_name }}</span>
          <span :class="['result-badge', item.result?.toLowerCase()]">{{ item.result }}</span>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { apiFetch, buildWsUrl } from '../api/client'
import { useAuthStore } from '../stores/auth'

type Plan = { id: number; name: string }
type TestCase = {
  id: number
  name: string
  judge_mode: string
  expected_keywords?: string | null
  fail_keywords?: string | null
  distance?: string | null
  angle?: string | null
  record_enabled?: boolean
  require_audio?: boolean
  trial_count?: number
  kws_expectation?: string
  pass_threshold_pct?: number
  max_false_accept_rate_pct?: number
}
type PlanCase = { id: number; test_plan_id: number; test_case_id: number; sort_order: number; enabled: boolean; case: TestCase | null }
type Port = { device: string; description: string; hwid: string }
type AudioDevice = { id: number; name: string; max_input_channels: number; max_output_channels: number; default_samplerate: number }
type WsEvent = Record<string, any>
type QueryValue = string | null

const auth = useAuthStore()
const route = useRoute()
const plans = ref<Plan[]>([])
const allCases = ref<TestCase[]>([])
const planCaseRows = ref<Array<{ case: TestCase; sort_order: number }>>([])
const selectedCaseIds = ref<number[]>([])
const executionMode = ref<'plan' | 'cases'>('plan')
const ports = ref<Port[]>([])
const audioDevices = ref<AudioDevice[]>([])
const message = ref('')
const error = ref('')
const currentRunId = ref<number | null>(null)
const ws = ref<WebSocket | null>(null)
const logs = ref<string[]>([])
const caseEvents = ref<any[]>([])
const status = reactive<Record<string, any>>({})
const positionRequest = ref<any | null>(null)
const manualRequest = ref<any | null>(null)
const manualReason = ref('')
const importedLogFile = ref<File | null>(null)
const running = computed(() => ['RUNNING', 'CASE_RUNNING', 'WAITING_POSITION_CONFIRM', 'WAITING_MANUAL_JUDGE', 'PAUSED'].includes(status.state))
const progressText = computed(() => status.case_index && status.total_cases ? `${status.case_index}/${status.total_cases}` : '-')
const inputDevices = computed(() => audioDevices.value.filter(item => item.max_input_channels > 0))
const outputDevices = computed(() => audioDevices.value.filter(item => item.max_output_channels > 0))

const form = reactive({
  sn: '',
  operator: auth.user?.display_name || '',
  test_plan_id: null as number | null,
  default_distance: '',
  default_angle: '',
  serial_port: '',
  baudrate: 115200,
  audio_output_device: '',
  audio_input_device: '',
  log_source: 'serial',
  imported_log_file: '',
  remark: '',
})
const importedLogMultiCaseRisk = computed(() => form.log_source === 'imported' && selectedCaseIds.value.length > 1)
const importedLogKwsRateRisk = computed(() => {
  if (form.log_source !== 'imported') return false
  const selected = executionMode.value === 'plan'
    ? planCaseRows.value.map(item => item.case).filter(item => selectedCaseIds.value.includes(item.id))
    : allCases.value.filter(item => selectedCaseIds.value.includes(item.id))
  return selected.some(item => item.judge_mode === 'kws_rate')
})

function parseSelectedCaseIds(value: QueryValue | QueryValue[] | undefined): number[] {
  if (!value) return []
  const raw = Array.isArray(value) ? value.find((item): item is string => typeof item === 'string' && !!item) : value
  if (!raw) return []
  try {
    const parsed = JSON.parse(raw)
    if (Array.isArray(parsed)) return parsed.map(item => Number(item)).filter(item => Number.isInteger(item) && item > 0)
  } catch {
    return raw.split(',').map(item => Number(item.trim())).filter(item => Number.isInteger(item) && item > 0)
  }
  return []
}

async function applyRunPresetFromQuery() {
  const query = route.query
  const selectedIds = parseSelectedCaseIds(query.selected_case_ids)
  const planIdRaw = Array.isArray(query.test_plan_id) ? query.test_plan_id[0] : query.test_plan_id
  const planId = planIdRaw ? Number(planIdRaw) : null
  form.sn = typeof query.sn === 'string' ? query.sn : ''
  form.operator = typeof query.operator === 'string' ? query.operator : (auth.user?.display_name || '')
  form.default_distance = typeof query.default_distance === 'string' ? query.default_distance : ''
  form.default_angle = typeof query.default_angle === 'string' ? query.default_angle : ''
  form.serial_port = typeof query.serial_port === 'string' ? query.serial_port : ''
  form.baudrate = typeof query.baudrate === 'string' && query.baudrate ? Number(query.baudrate) : 115200
  form.audio_output_device = typeof query.audio_output_device === 'string' ? query.audio_output_device : ''
  form.audio_input_device = typeof query.audio_input_device === 'string' ? query.audio_input_device : ''
  form.log_source = query.log_source === 'imported' ? 'imported' : 'serial'
  form.imported_log_file = typeof query.imported_log_file === 'string' ? query.imported_log_file : ''
  form.remark = typeof query.remark === 'string' ? query.remark : ''

  if (planId) {
    executionMode.value = 'plan'
    form.test_plan_id = planId
    await loadPlanCases(planId)
    selectedCaseIds.value = selectedIds.length ? selectedIds : planCaseRows.value.map(item => item.case.id)
  } else {
    executionMode.value = 'cases'
    form.test_plan_id = null
    selectedCaseIds.value = selectedIds
  }
}

async function loadBase() {
  plans.value = await apiFetch<Plan[]>('/api/test-plans')
  allCases.value = await apiFetch<TestCase[]>('/api/test-cases')
  await loadDevices()
}

async function loadDevices() {
  const serial = await apiFetch<{ items: Port[] }>('/api/devices/serial')
  ports.value = serial.items
  const audio = await apiFetch<{ items: AudioDevice[] }>('/api/devices/audio')
  audioDevices.value = audio.items
}

async function loadPlanCases(planId: number | null) {
  planCaseRows.value = []
  selectedCaseIds.value = []
  if (!planId) return
  const rows = await apiFetch<PlanCase[]>(`/api/test-plans/${planId}/cases`)
  planCaseRows.value = rows.filter(item => item.enabled && item.case).map(item => ({ case: item.case as TestCase, sort_order: item.sort_order }))
  selectedCaseIds.value = planCaseRows.value.map(item => item.case.id)
}

watch(() => form.test_plan_id, value => {
  if (executionMode.value === 'plan') loadPlanCases(value)
})

watch(executionMode, value => {
  selectedCaseIds.value = []
  if (value === 'plan') loadPlanCases(form.test_plan_id)
  else form.test_plan_id = null
})

function describeCase(item: TestCase) {
  const judgeMap: Record<string, string> = { serial_keyword: '日志关键字', kws_rate: 'KWS 唤醒率', manual: '人工确认', record_only: '仅记录' }
  const parts = [
    `判定：${judgeMap[item.judge_mode] || item.judge_mode}`,
    `距离：${item.distance || '继承本轮'}`,
    `角度：${item.angle || '继承本轮'}`,
  ]
  if (item.expected_keywords) parts.push(`期望：${item.expected_keywords}`)
  if (item.judge_mode === 'kws_rate') {
    parts.push(`轮数：${item.trial_count || 20}`)
    parts.push(item.kws_expectation === 'no_wake' ? '目标：防误唤醒' : '目标：应唤醒')
    parts.push(item.kws_expectation === 'no_wake' ? `最大误唤醒率：${item.max_false_accept_rate_pct || 5}%` : `阈值：${item.pass_threshold_pct || 90}%`)
  }
  if (item.record_enabled) parts.push('录音')
  parts.push(item.require_audio === false ? '可无音频' : '必须播放音频')
  return parts.join(' · ')
}

function selectAllPlanCases() {
  selectedCaseIds.value = planCaseRows.value.map(item => item.case.id)
}

function selectAllStandaloneCases() {
  selectedCaseIds.value = allCases.value.map(item => item.id)
}

function clearSelectedCases() {
  selectedCaseIds.value = []
}

function onLogFileChange(event: Event) {
  const target = event.target as HTMLInputElement
  importedLogFile.value = target.files?.[0] || null
}

async function uploadImportedLogIfNeeded() {
  if (form.log_source !== 'imported') {
    form.imported_log_file = ''
    return
  }
  if (!importedLogFile.value && !form.imported_log_file) {
    throw new Error('导入日志模式需要先选择日志文件')
  }
  if (!importedLogFile.value) return
  const body = new FormData()
  body.append('file', importedLogFile.value)
  const result = await apiFetch<{ stored_path: string }>('/api/test-runs/import-log', { method: 'POST', body })
  form.imported_log_file = result.stored_path
}

function buildRunPayload() {
  if (!selectedCaseIds.value.length) throw new Error('请至少选择一个测试用例')
  if (executionMode.value === 'plan' && !form.test_plan_id) throw new Error('请选择测试计划')
  if (form.log_source === 'imported' && selectedCaseIds.value.length > 1) throw new Error('导入日志模式当前仅支持一次执行 1 个用例，请减少勾选数量或切换为串口实时获取')
  if (form.log_source === 'imported' && importedLogKwsRateRisk.value) throw new Error('KWS 唤醒率模式必须使用串口实时日志，不能使用导入日志文件')
  if (form.log_source === 'serial' && !form.serial_port) throw new Error('串口实时日志模式必须选择串口号')
  return {
    ...form,
    test_plan_id: executionMode.value === 'plan' ? form.test_plan_id : null,
    selected_case_ids: selectedCaseIds.value,
  }
}

async function startRun() {
  error.value = ''
  message.value = ''
  logs.value = []
  caseEvents.value = []
  positionRequest.value = null
  manualRequest.value = null
  Object.keys(status).forEach(key => delete status[key])
  try {
    await uploadImportedLogIfNeeded()
    const payload = buildRunPayload()
    const row = await apiFetch<{ id: number }>('/api/test-runs/start', { method: 'POST', body: JSON.stringify(payload) })
    currentRunId.value = row.id
    message.value = `测试任务已启动：#${row.id}`
    connectWs(row.id)
  } catch (exc: any) {
    error.value = exc.message || String(exc)
  }
}

function connectWs(runId: number) {
  ws.value?.close()
  const socket = new WebSocket(buildWsUrl(`/api/test-runs/ws/${runId}`))
  ws.value = socket
  socket.onmessage = (event) => handleEvent(JSON.parse(event.data))
  socket.onerror = () => { error.value = 'WebSocket 连接异常' }
}

function handleEvent(event: WsEvent) {
  if (event.type === 'serial_log') {
    logs.value.push(event.line)
    if (logs.value.length > 600) logs.value.shift()
    return
  }
  logs.value.push(`[${event.time || ''}] ${event.type}${event.message ? ' · ' + event.message : ''}`)
  if (event.type === 'status') Object.assign(status, event)
  if (event.type === 'position_confirm_required') positionRequest.value = event
  if (event.type === 'position_confirmed') positionRequest.value = null
  if (event.type === 'manual_judge_required') { manualRequest.value = event; manualReason.value = '' }
  if (event.type === 'manual_judge_submitted') manualRequest.value = null
  if (event.type === 'case_finished') caseEvents.value.push({ ...event, key: `${event.case_name}-${caseEvents.value.length}` })
  if (event.type === 'run_finished') {
    status.state = 'FINISHED'
    status.overall_result = event.result
    positionRequest.value = null
    manualRequest.value = null
  }
}

async function stopRun() {
  if (!currentRunId.value) return
  await apiFetch(`/api/test-runs/${currentRunId.value}/stop`, { method: 'POST' })
}

async function pauseRun() {
  if (!currentRunId.value) return
  await apiFetch(`/api/test-runs/${currentRunId.value}/pause`, { method: 'POST' })
}

async function resumeRun() {
  if (!currentRunId.value) return
  await apiFetch(`/api/test-runs/${currentRunId.value}/resume`, { method: 'POST' })
}

async function skipCurrent() {
  if (!currentRunId.value) return
  await apiFetch(`/api/test-runs/${currentRunId.value}/skip-current`, { method: 'POST' })
}

async function confirmPosition() {
  if (!currentRunId.value) return
  await apiFetch(`/api/test-runs/${currentRunId.value}/position-confirm`, { method: 'POST', body: JSON.stringify({ confirmed: true }) })
  positionRequest.value = null
}

async function manualJudge(result: string) {
  if (!currentRunId.value) return
  await apiFetch(`/api/test-runs/${currentRunId.value}/manual-judge`, {
    method: 'POST',
    body: JSON.stringify({ result, fail_reason: manualReason.value }),
  })
  manualRequest.value = null
}

onMounted(async () => {
  await loadBase()
  if (Object.keys(route.query).length) {
    await applyRunPresetFromQuery()
  }
})
</script>
