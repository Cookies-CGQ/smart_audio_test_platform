<template>
  <div class="auth-page">
    <div class="auth-card compact">
      <form class="auth-form full" @submit.prevent="submit">
        <div class="eyebrow">首次注册用户将自动成为管理员</div>
        <h2>注册账号</h2>
        <label>用户名</label>
        <input v-model="username" autocomplete="username" placeholder="至少 3 位" />
        <label>显示名称</label>
        <input v-model="displayName" placeholder="用于左下角显示" />
        <label>密码</label>
        <input v-model="password" type="password" autocomplete="new-password" placeholder="至少 6 位" />
        <button class="primary-btn" :disabled="loading">{{ loading ? '注册中...' : '注册并登录' }}</button>
        <p v-if="error" class="error-text">{{ error }}</p>
        <p class="muted">已有账号？<RouterLink to="/login">返回登录</RouterLink></p>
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
const displayName = ref('')
const password = ref('')
const loading = ref(false)
const error = ref('')

async function submit() {
  loading.value = true
  error.value = ''
  try {
    await auth.register(username.value, displayName.value, password.value)
    router.push('/')
  } catch (e) {
    error.value = e instanceof Error ? e.message : '注册失败'
  } finally {
    loading.value = false
  }
}
</script>
