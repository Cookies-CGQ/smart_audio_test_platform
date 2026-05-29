<template>
  <div class="split-grid wide-left runs-workspace">
    <div class="runs-column">
      <div class="panel-section runs-panel runs-filter-panel">
        <div class="runs-section-head">
          <div>
            <h2>测试记录</h2>
            <p>按 SN、结果、测试人员和日期范围快速筛选历史测试任务。</p>
          </div>
        </div>
        <div class="filter-grid runs-filter-grid">
          <label>SN<input v-model="filters.sn" placeholder="SN 模糊查询" /></label>
          <label>结果
            <select v-model="filters.result">
              <option value="">全部</option>
              <option value="PASS">PASS</option>
              <option value="FAIL">FAIL</option>
              <option value="NEED_REVIEW">NEED_REVIEW</option>
              <option value="ABORT">ABORT</option>
            </select>
          </label>
          <label>测试人员<input v-model="filters.operator" placeholder="人员" /></label>
          <label>开始日期<input v-model="filters.date_from" type="date" /></label>
          <label>结束日期<input v-model="filters.date_to" type="date" /></label>
        </div>
        <div class="button-row">
          <button class="secondary-btn" @click="load">查询 / 刷新</button>
          <button class="mini-btn" @click="clearFilters">清空条件</button>
        </div>
      </div>

      <div class="panel-section runs-panel runs-list-panel">
        <div class="runs-list-head">
          <strong>记录列表</strong>
          <span>{{ runs.length }} 条</span>
        </div>
        <div
          v-for="run in runs"
          :key="run.id"
          :class="['list-row selectable run-row', selectedRun?.id === run.id ? 'active-row' : '']"
          @click="selectRun(run)"
        >
          <div>
            <strong>#{{ run.id }} · SN {{ run.sn }}</strong>
            <p>{{ run.operator }} · {{ run.default_distance || '-' }} · {{ run.default_angle || '-' }} · {{ formatTime(run.start_time) }}</p>
          </div>
          <span :class="['result-badge', run.overall_result.toLowerCase()]">{{ run.overall_result }}</span>
        </div>
        <p v-if="error" class="error-text">{{ error }}</p>
      </div>
    </div>

    <div class="panel-section runs-panel runs-detail-panel sticky-panel">
      <div class="runs-section-head">
        <div>
          <h2>测试详情</h2>
          <p>查看执行参数、结果明细、日志与报告导出。</p>
        </div>
      </div>
      <div v-if="!selectedRun" class="empty-state">请选择一条测试记录</div>
      <template v-else>
        <div class="status-grid">
          <div><span>Run ID</span><strong>#{{ selectedRun.id }}</strong></div>
          <div><span>SN</span><strong>{{ selectedRun.sn }}</strong></div>
          <div><span>总结果</span><strong>{{ selectedRun.overall_result }}</strong></div>
          <div><span>距离</span><strong>{{ selectedRun.default_distance || '-' }}</strong></div>
          <div><span>角度</span><strong>{{ selectedRun.default_angle || '-' }}</strong></div>
          <div><span>串口</span><strong>{{ selectedRun.serial_port || '-' }}</strong></div>
          <div><span>波特率</span><strong>{{ selectedRun.baudrate || '-' }}</strong></div>
        </div>
        <div class="detail-card">
          <div class="detail-title">
            <strong>执行参数快照</strong>
            <button class="mini-btn" @click="reuseRun">按原参数带回执行页</button>
          </div>
          <p>测试人员：{{ selectedRun.operator }}</p>
          <p>执行来源：{{ selectedRun.test_plan_id ? `测试计划 #${selectedRun.test_plan_id}` : '临时选择用例' }}</p>
          <p>日志来源：{{ selectedRun.log_source === 'serial' ? '串口实时' : '导入日志文件' }}</p>
          <p>播放设备：{{ selectedRun.audio_output_device || '默认播放设备' }}</p>
          <p>录音设备：{{ selectedRun.audio_input_device || '默认录音设备' }}</p>
          <p>导入日志：{{ selectedRun.imported_log_file || '-' }}</p>
          <p>选中用例：{{ selectedCaseSummary }}</p>
          <p>开始时间：{{ formatTime(selectedRun.start_time) }}</p>
          <p>结束时间：{{ selectedRun.end_time ? formatTime(selectedRun.end_time) : '-' }}</p>
          <p v-if="selectedRun.remark">备注：{{ selectedRun.remark }}</p>
        </div>
        <div class="button-row">
          <button class="secondary-btn" @click="downloadHtml">下载 HTML 报告</button>
          <button class="secondary-btn" @click="downloadXlsx">下载 Excel 报告</button>
          <button class="secondary-btn" @click="downloadFullLog">下载完整串口日志</button>
          <button class="secondary-btn" @click="downloadArchive">下载完整归档 ZIP</button>
          <button class="primary-btn" @click="rerunFailed">重跑失败/待复核用例</button>
          <button class="danger-btn" @click="removeRun">删除本条记录</button>
        </div>
        <p v-if="message" class="success-text">{{ message }}</p>
        <h3>用例结果</h3>
        <div v-for="item in results" :key="item.id" class="detail-card">
          <div class="detail-title">
            <strong>{{ item.case_name }}</strong>
            <span :class="['result-badge', item.result.toLowerCase()]">{{ item.result }}</span>
          </div>
          <p>{{ item.judge_mode }} · 距离 {{ item.distance || '-' }} · 角度 {{ item.angle || '-' }}</p>
          <p v-if="item.judge_mode === 'kws_rate'" class="success-text">
            <template v-if="item.kws_expectation === 'no_wake'">
              误唤醒率：{{ formatWakeRate(item.false_accept_rate) }} · 误唤醒 {{ item.false_accept_count || 0 }}/{{ item.trial_count || 0 }} · 通过 {{ item.success_count || 0 }}/{{ item.trial_count || 0 }}
            </template>
            <template v-else>
              唤醒率：{{ formatWakeRate(item.wake_rate) }} · 成功 {{ item.success_count || 0 }}/{{ item.trial_count || 0 }} · 超时 {{ item.timeout_count || 0 }}
            </template>
          </p>
          <p v-if="item.judge_mode === 'kws_rate' && item.avg_latency_ms != null" class="muted">
            平均时延：{{ formatLatency(item.avg_latency_ms) }} · P95：{{ formatLatency(item.p95_latency_ms) }}
          </p>
          <p v-if="item.expected_keywords">期望关键字：{{ item.expected_keywords }}</p>
          <p v-if="item.fail_keywords">失败关键字：{{ item.fail_keywords }}</p>
          <p v-if="item.fail_reason" class="error-text">失败原因：{{ item.fail_reason }}</p>
          <p v-if="item.matched_log" class="success-text">匹配日志：{{ item.matched_log }}</p>
          <div v-if="parseTrialDetails(item).length" class="hint-card">
            <strong>轮次明细</strong>
            <div v-for="trial in parseTrialDetails(item)" :key="`${item.id}-${trial.trial_index}`">
              第 {{ trial.trial_index }} 轮：{{ trial.result }}{{ trial.latency_ms != null ? ` · ${formatLatency(trial.latency_ms)}` : '' }}{{ trial.reason ? ` · ${trial.reason}` : '' }}
            </div>
          </div>
          <div class="button-row">
            <button class="mini-btn" @click="downloadCaseLog(item)">下载用例日志</button>
            <button class="mini-btn" :disabled="!item.record_file" @click="downloadRecording(item)">下载录音</button>
            <button class="mini-btn" @click="openOverride(item)">人工覆盖结果</button>
          </div>
        </div>
      </template>

      <div v-if="overrideTarget" class="action-card">
        <h3>人工覆盖结果：{{ overrideTarget.case_name }}</h3>
        <label>结果
          <select v-model="overrideForm.result">
            <option value="PASS">PASS</option>
            <option value="FAIL">FAIL</option>
            <option value="SKIP">SKIP</option>
            <option value="NEED_REVIEW">NEED_REVIEW</option>
          </select>
        </label>
        <label>原因 / 备注<textarea v-model="overrideForm.fail_reason" placeholder="建议填写覆盖原因，便于追溯"></textarea></label>
        <div class="button-row">
          <button class="primary-btn" @click="submitOverride">保存覆盖</button>
          <button class="secondary-btn" @click="overrideTarget = null">取消</button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { apiFetch, downloadFile } from '../api/client'

type Run = {
  id: number
  sn: string
  test_plan_id?: number | null
  operator: string
  default_distance?: string | null
  default_angle?: string | null
  serial_port?: string | null
  baudrate?: number | null
  audio_output_device?: string | null
  audio_input_device?: string | null
  log_source: string
  imported_log_file?: string | null
  selected_case_ids?: string | null
  start_time: string
  end_time?: string | null
  overall_result: string
  remark?: string | null
}
type Result = {
  id: number
  case_name: string
  judge_mode: string
  distance?: string
  angle?: string
  expected_keywords?: string
  fail_keywords?: string
  result: string
  fail_reason?: string
  matched_log?: string
  serial_log_file?: string
  record_file?: string
  trial_count?: number | null
  kws_expectation?: string | null
  success_count?: number | null
  fail_count?: number | null
  timeout_count?: number | null
  wake_rate?: number | null
  false_accept_count?: number | null
  false_accept_rate?: number | null
  avg_latency_ms?: number | null
  p95_latency_ms?: number | null
  trial_details_json?: string | null
}
type TrialDetail = { trial_index: number; result: string; reason?: string | null; latency_ms?: number | null }
const router = useRouter()
const runs = ref<Run[]>([])
const selectedRun = ref<Run | null>(null)
const results = ref<Result[]>([])
const error = ref('')
const message = ref('')
const filters = reactive({ sn: '', result: '', operator: '', date_from: '', date_to: '' })
const overrideTarget = ref<Result | null>(null)
const overrideForm = reactive({ result: 'PASS', fail_reason: '' })
const selectedCaseSummary = computed(() => {
  const raw = selectedRun.value?.selected_case_ids
  if (!raw) return selectedRun.value?.test_plan_id ? '按测试计划执行' : '-'
  try {
    const items = JSON.parse(raw)
    return Array.isArray(items) && items.length ? items.join(', ') : '-'
  } catch {
    return raw
  }
})

function queryString() {
  const params = new URLSearchParams()
  Object.entries(filters).forEach(([key, value]) => { if (value) params.set(key, value) })
  const q = params.toString()
  return q ? `?${q}` : ''
}
async function load() {
  error.value = ''; message.value = ''
  runs.value = await apiFetch<Run[]>(`/api/test-runs${queryString()}`)
}
function clearFilters() {
  filters.sn = ''; filters.result = ''; filters.operator = ''; filters.date_from = ''; filters.date_to = ''
  load()
}
async function selectRun(run: Run) {
  selectedRun.value = run
  results.value = await apiFetch<Result[]>(`/api/test-runs/${run.id}/results`)
  overrideTarget.value = null
  message.value = ''
  error.value = ''
}
function formatTime(value: string) { return new Date(value).toLocaleString() }
function formatWakeRate(value?: number | null) { return value == null ? '-' : `${value.toFixed(2)}%` }
function formatLatency(value?: number | null) { return value == null ? '-' : `${value.toFixed(2)} ms` }
function parseTrialDetails(item: Result): TrialDetail[] {
  if (!item.trial_details_json) return []
  try {
    const parsed = JSON.parse(item.trial_details_json)
    return Array.isArray(parsed) ? parsed : []
  } catch {
    return []
  }
}
function downloadHtml() { if (selectedRun.value) downloadFile(`/api/reports/${selectedRun.value.id}/html`, `run_${selectedRun.value.id}_report.html`) }
function downloadXlsx() { if (selectedRun.value) downloadFile(`/api/reports/${selectedRun.value.id}/xlsx`, `run_${selectedRun.value.id}_report.xlsx`) }
function downloadFullLog() { if (selectedRun.value) downloadFile(`/api/test-runs/${selectedRun.value.id}/serial-log`, `run_${selectedRun.value.id}_full_serial.log`) }
function downloadArchive() { if (selectedRun.value) downloadFile(`/api/test-runs/${selectedRun.value.id}/archive`, `run_${selectedRun.value.id}_archive.zip`) }
function downloadCaseLog(item: Result) { downloadFile(`/api/test-runs/results/${item.id}/serial-log`, `case_${item.id}_serial.log`) }
function downloadRecording(item: Result) { downloadFile(`/api/test-runs/results/${item.id}/recording`, `case_${item.id}_record.wav`) }
function openOverride(item: Result) {
  overrideTarget.value = item
  overrideForm.result = item.result
  overrideForm.fail_reason = item.fail_reason || ''
}
async function submitOverride() {
  if (!overrideTarget.value || !selectedRun.value) return
  const row = await apiFetch<Result>(`/api/test-runs/results/${overrideTarget.value.id}`, { method: 'PUT', body: JSON.stringify(overrideForm) })
  const idx = results.value.findIndex(item => item.id === row.id)
  if (idx >= 0) results.value[idx] = row
  const fresh = await apiFetch<Run>(`/api/test-runs/${selectedRun.value.id}`)
  selectedRun.value = fresh
  const runIdx = runs.value.findIndex(item => item.id === fresh.id)
  if (runIdx >= 0) runs.value[runIdx] = fresh
  overrideTarget.value = null
  message.value = '结果已人工覆盖，并重新生成报告'
}
async function rerunFailed() {
  if (!selectedRun.value) return
  try {
    const row = await apiFetch<Run>(`/api/test-runs/${selectedRun.value.id}/rerun-failed`, { method: 'POST', body: JSON.stringify({ include_need_review: true }) })
    message.value = `已创建重跑任务 #${row.id}，可到“执行测试”页面查看实时状态，或稍后刷新记录。`
    await load()
  } catch (exc: any) {
    error.value = exc.message || String(exc)
  }
}
async function removeRun() {
  if (!selectedRun.value) return
  error.value = ''
  message.value = ''
  if (!confirm(`确认删除测试记录 #${selectedRun.value.id}（SN ${selectedRun.value.sn}）？`)) return
  try {
    await apiFetch(`/api/test-runs/${selectedRun.value.id}`, { method: 'DELETE' })
    const removedId = selectedRun.value.id
    selectedRun.value = null
    results.value = []
    overrideTarget.value = null
    message.value = `测试记录 #${removedId} 已删除`
    await load()
  } catch (exc: any) {
    error.value = exc.message || String(exc)
  }
}
function reuseRun() {
  if (!selectedRun.value) return
  const run = selectedRun.value
  router.push({
    path: '/execute',
    query: {
      sn: run.sn,
      test_plan_id: run.test_plan_id != null ? String(run.test_plan_id) : '',
      selected_case_ids: run.selected_case_ids || '',
      operator: run.operator,
      default_distance: run.default_distance || '',
      default_angle: run.default_angle || '',
      serial_port: run.serial_port || '',
      baudrate: run.baudrate != null ? String(run.baudrate) : '',
      audio_output_device: run.audio_output_device || '',
      audio_input_device: run.audio_input_device || '',
      log_source: run.log_source || 'serial',
      imported_log_file: run.imported_log_file || '',
      remark: run.remark || '',
    },
  })
}
onMounted(load)
</script>
