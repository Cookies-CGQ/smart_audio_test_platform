<template>
  <div class="split-grid wide-left">
    <div class="panel-section">
      <h2>创建测试计划</h2>
      <label>计划名称<input v-model="name" placeholder="例如 Wakeup Test V1" /></label>
      <label>描述<textarea v-model="description"></textarea></label>
      <div class="button-row">
        <button class="primary-btn" @click="create">保存</button>
        <label class="secondary-btn file-btn">
          导入计划 JSON
          <input type="file" accept="application/json,.json" @change="importPlan" />
        </label>
      </div>

      <h2 class="section-title">测试计划列表</h2>
      <div v-for="plan in plans" :key="plan.id" :class="['list-row selectable', selectedPlan?.id === plan.id ? 'active-row' : '']" @click="selectPlan(plan)">
        <div><strong>{{ plan.name }}</strong><p>{{ plan.description || '无描述' }}</p></div>
        <span class="badge">{{ plan.is_active ? '启用' : '停用' }}</span>
      </div>
      <p v-if="error" class="error-text">{{ error }}</p>
    </div>

    <div class="panel-section">
      <h2>计划用例配置</h2>
      <div v-if="!selectedPlan" class="empty-state">请选择左侧测试计划</div>
      <template v-else>
        <div class="detail-title">
          <div>
            <strong>{{ selectedPlan.name }}</strong>
            <p class="muted">{{ selectedPlan.description || '无描述' }}</p>
          </div>
          <button class="secondary-btn" @click="exportPlan">导出 JSON</button>
        </div>
        <div class="hint-card">
          勾选需要执行的用例，并通过右侧顺序值控制执行顺序。导出的 JSON 会包含计划和用例配置，但不会复制音频文件本体。
        </div>
        <div v-for="testCase in cases" :key="testCase.id" class="case-select-row">
          <label class="check-line">
            <input type="checkbox" :checked="isChecked(testCase.id)" @change="toggleCaseEvent(testCase.id, $event)" />
            <span>{{ testCase.name }}</span>
          </label>
          <input class="sort-input" type="number" :value="sortOf(testCase.id)" @input="setSortEvent(testCase.id, $event)" />
        </div>
        <div class="button-row">
          <button class="primary-btn" @click="savePlanCases">保存计划用例</button>
          <button class="danger-btn" @click="removePlan">删除计划</button>
        </div>
        <p v-if="message" class="success-text">{{ message }}</p>
      </template>
    </div>
  </div>
</template>

<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { apiFetch } from '../api/client'

type Plan = { id: number; name: string; description?: string; is_active: boolean }
type Case = { id: number; name: string }
type Link = { test_case_id: number; sort_order: number; enabled: boolean }
const plans = ref<Plan[]>([])
const cases = ref<Case[]>([])
const selectedPlan = ref<Plan | null>(null)
const links = ref<Link[]>([])
const name = ref('')
const description = ref('')
const message = ref('')
const error = ref('')

async function load() {
  plans.value = await apiFetch<Plan[]>('/api/test-plans')
  cases.value = await apiFetch<Case[]>('/api/test-cases')
}
async function create() {
  error.value = ''; message.value = ''
  if (!name.value.trim()) { error.value = '请输入测试计划名称'; return }
  await apiFetch('/api/test-plans', { method: 'POST', body: JSON.stringify({ name: name.value, description: description.value, is_active: true }) })
  name.value = ''; description.value = ''; message.value = '测试计划已创建'; await load()
}
async function selectPlan(plan: Plan) {
  selectedPlan.value = plan
  const rows = await apiFetch<any[]>(`/api/test-plans/${plan.id}/cases`)
  links.value = rows.map(row => ({ test_case_id: row.test_case_id, sort_order: row.sort_order, enabled: row.enabled }))
  message.value = ''; error.value = ''
}
function isChecked(caseId: number) { return links.value.some(item => item.test_case_id === caseId && item.enabled) }
function sortOf(caseId: number) { return links.value.find(item => item.test_case_id === caseId)?.sort_order ?? links.value.length }
function toggleCase(caseId: number, checked: boolean) {
  const item = links.value.find(row => row.test_case_id === caseId)
  if (item) item.enabled = checked
  else links.value.push({ test_case_id: caseId, sort_order: links.value.length + 1, enabled: checked })
}
function toggleCaseEvent(caseId: number, event: Event) {
  toggleCase(caseId, (event.target as HTMLInputElement).checked)
}
function setSort(caseId: number, value: number) {
  const item = links.value.find(row => row.test_case_id === caseId)
  if (item) item.sort_order = value
  else links.value.push({ test_case_id: caseId, sort_order: value, enabled: true })
}
function setSortEvent(caseId: number, event: Event) {
  setSort(caseId, Number((event.target as HTMLInputElement).value))
}
async function savePlanCases() {
  if (!selectedPlan.value) return
  await apiFetch(`/api/test-plans/${selectedPlan.value.id}/cases`, { method: 'PUT', body: JSON.stringify({ items: links.value.filter(item => item.enabled).sort((a, b) => a.sort_order - b.sort_order) }) })
  message.value = '计划用例已保存'
  await selectPlan(selectedPlan.value)
}
async function exportPlan() {
  if (!selectedPlan.value) return
  const data = await apiFetch<any>(`/api/test-plans/${selectedPlan.value.id}/export`)
  const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' })
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = `${selectedPlan.value.name || 'test_plan'}.json`
  a.click()
  URL.revokeObjectURL(url)
}
async function importPlan(event: Event) {
  error.value = ''; message.value = ''
  const input = event.target as HTMLInputElement
  const file = input.files?.[0]
  if (!file) return
  try {
    const text = await file.text()
    const payload = JSON.parse(text)
    await apiFetch('/api/test-plans/import', { method: 'POST', body: JSON.stringify(payload) })
    message.value = '测试计划已导入'
    await load()
  } catch (exc: any) {
    error.value = exc.message || '导入失败，请检查 JSON 格式'
  } finally {
    input.value = ''
  }
}
async function removePlan() {
  if (!selectedPlan.value) return
  if (!confirm(`确认删除测试计划「${selectedPlan.value.name}」？`)) return
  await apiFetch(`/api/test-plans/${selectedPlan.value.id}`, { method: 'DELETE' })
  selectedPlan.value = null
  links.value = []
  message.value = '测试计划已删除'
  await load()
}
onMounted(load)
</script>
