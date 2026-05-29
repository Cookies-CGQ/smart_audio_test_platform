<template>
  <div class="auth-page">
    <div class="auth-card">
      <div class="auth-visual">
        <div class="brand-mark large">A</div>
        <h1>智能硬件音频系统自动测试软件</h1>
        <p>单机 Web 测试、串口日志捕捉、音频播放、人工确认与测试报告。</p>
      </div>
      <form class="auth-form" @submit.prevent="submit">
        <div class="eyebrow">欢迎回来</div>
        <h2>登录</h2>
        <label>用户名</label>
        <input v-model="username" autocomplete="username" placeholder="请输入用户名" />
        <label>密码</label>
        <input v-model="password" type="password" autocomplete="current-password" placeholder="请输入密码" />
        <button class="primary-btn" :disabled="loading">{{ loading ? '登录中...' : '登录' }}</button>
        <p v-if="error" class="error-text">{{ error }}</p>
        <p class="muted">还没有账号？<RouterLink to="/register">立即注册</RouterLink></p>
      </form>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '../stores/auth'

const auth = useAuthStore()
const router = useRouter()
const username = ref('')
const password = ref('')
const loading = ref(false)
const error = ref('')

async function submit() {
  loading.value = true
  error.value = ''
  try {
    await auth.login(username.value, password.value)
    router.push('/')
  } catch (e) {
    error.value = e instanceof Error ? e.message : '登录失败'
  } finally {
    loading.value = false
  }
}
</script>
