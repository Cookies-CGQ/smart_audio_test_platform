<template>
  <div class="about-page">
    <section class="about-hero">
      <div class="about-icon">♪</div>
      <h2>智能硬件音频系统自动测试软件</h2>
      <p>面向智能硬件音频功能验证的单机 Web 测试平台，覆盖音频播放、串口日志采集、结果判定与报告归档。</p>
    </section>

    <section class="about-panel">
      <div class="about-table">
        <div class="about-row">
          <div class="about-label">产品名称</div>
          <div class="about-value">智能硬件音频系统自动测试软件</div>
        </div>
        <div class="about-row">
          <div class="about-label">版本</div>
          <div class="about-value">V1.0</div>
        </div>
        <div class="about-row">
          <div class="about-label">部署模式</div>
        </div>
        <div class="about-row">
          <div class="about-label">核心能力</div>
          <div class="about-value">测试计划、测试执行、日志判定、录音保存、报告导出</div>
        </div>
        <div class="about-row">
          <div class="about-label">适用场景</div>
          <div class="about-value">KWS 唤醒词验证、误唤醒排查、近场/远场音频功能测试</div>
        </div>
        <div class="about-row">
          <div class="about-label">技术栈</div>
          <div class="about-value about-tags">
            <span>Vue 3</span>
            <span>TypeScript</span>
            <span>FastAPI</span>
            <span>SQLite</span>
            <span>WebSocket</span>
            <span>Docker</span>
          </div>
        </div>
      </div>
    </section>

    <section class="about-panel about-license-panel">
      <div class="about-license-head">
        <div>
          <h3>授权信息</h3>
          <p>当前系统已完成授权激活。</p>
        </div>
        <span class="about-license-status">已授权</span>
      </div>
      <div class="about-license-box">
        <div>
          <span class="about-license-label">授权码</span>
          <code>L8M9N-0O1P2-Q3R4S-5T6U7</code>
        </div>
        <button class="mini-btn" @click="copyLicenseKey">{{ copied ? '已复制' : '复制授权码' }}</button>
      </div>
    </section>

    <section class="about-panel">
      <h3>功能特性</h3>
      <ul class="about-list">
        <li>支持音频文件上传、管理与测试用例绑定。</li>
        <li>支持测试用例、测试计划配置及顺序编排。</li>
        <li>支持串口实时日志与导入日志两种判定来源。</li>
        <li>支持播放前录音、同步录音、人工确认和关键字自动判定。</li>
        <li>支持测试过程实时状态推送、暂停、继续、跳过与停止。</li>
        <li>支持 HTML、Excel、ZIP 报告导出及测试记录追溯。</li>
        <li>支持管理员用户管理与首次注册自动初始化管理员。</li>
      </ul>
    </section>

    <section class="about-panel">
      <h3>版权信息</h3>
      <div class="about-copy">
        <p>Copyright © 2025 合肥闻欣尔悦信息科技有限公司</p>
      </div>
    </section>
  </div>
</template>

<script setup lang="ts">
import { ref } from 'vue'

const licenseKey = 'L8M9N-0O1P2-Q3R4S-5T6U7'
const copied = ref(false)

async function copyLicenseKey() {
  try {
    await navigator.clipboard.writeText(licenseKey)
  } catch {
    const input = document.createElement('textarea')
    input.value = licenseKey
    input.setAttribute('readonly', 'true')
    input.style.position = 'absolute'
    input.style.left = '-9999px'
    document.body.appendChild(input)
    input.select()
    document.execCommand('copy')
    document.body.removeChild(input)
  }
  copied.value = true
  window.setTimeout(() => {
    copied.value = false
  }, 1800)
}
</script>
