<template>
  <div class="app-shell">
    <aside class="sidebar">
      <div class="brand">
        <div class="brand-mark">A</div>
        <div>
          <div class="brand-title">智能硬件音频系统自动测试软件</div>
          <div class="brand-subtitle">V1.0</div>
        </div>
      </div>

      <nav class="nav-list">
        <RouterLink v-for="item in visibleNav" :key="item.path" :to="item.path" class="nav-item">
          <span class="nav-icon">{{ item.icon }}</span>
          <span>{{ item.name }}</span>
        </RouterLink>
      </nav>

      <div class="user-box" @click="toggleUserMenu">
        <div class="avatar">{{ initials }}</div>
        <div class="user-meta">
          <div class="user-name">{{ auth.user?.display_name }}</div>
          <div class="user-role">{{ auth.user?.role === 'admin' ? '管理员' : '测试员' }}</div>
        </div>
        <div class="chevron">⌄</div>
        <div v-if="showUserMenu" class="user-menu">
          <button @click.stop="logout">退出登录</button>
        </div>
      </div>
    </aside>

    <main class="main-panel">
      <header class="topbar">
        <div>
          <div class="eyebrow">智能硬件音频系统自动测试软件</div>
          <h1>{{ pageTitle }}</h1>
        </div>
      </header>
      <section class="content-card">
        <RouterView />
      </section>
    </main>
  </div>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useAuthStore } from '../stores/auth'

const auth = useAuthStore()
const router = useRouter()
const route = useRoute()
const showUserMenu = ref(false)

const nav = [
  { path: '/', name: '工作台 / 使用引导', icon: '◇' },
  { path: '/audio', name: '1 音频文件', icon: '♪' },
  { path: '/cases', name: '2 测试用例', icon: '▦' },
  { path: '/plans', name: '3 测试计划', icon: '▣' },
  { path: '/execute', name: '4 测试执行', icon: '▶' },
  { path: '/runs', name: '5 测试记录', icon: '◎' },
  { path: '/serial', name: '工具 · 串口调试', icon: '⌁' },
  { path: '/users', name: '管理 · 用户管理', icon: '◉', admin: true },
  { path: '/about', name: '关于', icon: 'ⓘ' },
]

const visibleNav = computed(() => nav.filter(item => !item.admin || auth.user?.role === 'admin'))
const initials = computed(() => (auth.user?.display_name || auth.user?.username || 'U').slice(0, 1).toUpperCase())
const pageTitle = computed(() => visibleNav.value.find(item => item.path === route.path)?.name || '工作台')

function toggleUserMenu() {
  showUserMenu.value = !showUserMenu.value
}

function logout() {
  auth.logout()
  router.push('/login')
}
</script>
