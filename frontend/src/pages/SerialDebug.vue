<template>
  <div class="split-grid">
    <div class="panel-section">
      <h2>串口设备</h2>
      <div class="form-grid single">
        <label>串口号
          <select v-model="selectedPort">
            <option value="">请选择串口</option>
            <option v-for="port in ports" :key="port.device" :value="port.device">{{ port.device }} · {{ port.description }}</option>
          </select>
        </label>
        <label>波特率<input v-model.number="baudrate" /></label>
      </div>
      <div class="button-row">
        <button class="secondary-btn" @click="loadSerial">扫描串口</button>
        <button class="primary-btn" :disabled="connected" @click="connect">打开串口</button>
        <button class="danger-btn" :disabled="!connected" @click="disconnect">关闭串口</button>
      </div>
      <label>发送内容<textarea v-model="sendText" placeholder="可选：输入串口命令"></textarea></label>
      <button class="mini-btn" :disabled="!connected" @click="sendCommand">发送</button>
      <p v-if="error" class="error-text">{{ error }}</p>

      <h3>扫描结果</h3>
      <div v-for="port in ports" :key="port.device" class="list-row">
        <div><strong>{{ port.device }}</strong><p>{{ port.description }} · {{ port.hwid }}</p></div>
      </div>
    </div>
    <div class="panel-section log-panel">
      <h2>实时日志窗口</h2>
      <div class="terminal tall">
        <div v-for="(line, idx) in logs" :key="idx">{{ line }}</div>
        <div v-if="!logs.length" class="terminal-muted">打开串口后实时显示日志</div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { apiFetch, buildWsUrl } from '../api/client'

type Port = { device: string; description: string; hwid: string }
const ports = ref<Port[]>([])
const selectedPort = ref('')
const baudrate = ref(115200)
const logs = ref<string[]>([])
const ws = ref<WebSocket | null>(null)
const sendText = ref('')
const error = ref('')
const connected = ref(false)

async function loadSerial() {
  const data = await apiFetch<{ items: Port[] }>('/api/devices/serial')
  ports.value = data.items
  if (!selectedPort.value && data.items.length) selectedPort.value = data.items[0].device
}

function connect() {
  error.value = ''
  logs.value = []
  const port = encodeURIComponent(selectedPort.value)
  const socket = new WebSocket(buildWsUrl(`/ws/serial-debug?port=${port}&baudrate=${baudrate.value}`))
  ws.value = socket
  socket.onopen = () => { connected.value = true }
  socket.onmessage = (event) => {
    const data = JSON.parse(event.data)
    if (data.line) logs.value.push(data.line)
    else logs.value.push(`[${data.type}] ${data.message || ''}`)
    if (logs.value.length > 1000) logs.value.shift()
  }
  socket.onerror = () => { error.value = '串口 WebSocket 连接异常' }
  socket.onclose = () => { connected.value = false; logs.value.push('[status] 串口连接已关闭') }
}

function disconnect() {
  ws.value?.close()
  ws.value = null
  connected.value = false
}

function sendCommand() {
  if (!ws.value || !sendText.value) return
  ws.value.send(`send:${sendText.value}`)
}

onMounted(loadSerial)
</script>
