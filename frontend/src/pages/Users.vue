<template>
  <div class="panel-section">
    <h2>用户管理</h2>
    <p class="muted">第一个注册用户自动成为管理员。系统必须至少保留一个启用状态的管理员；当前管理员不能修改自己的角色或删除自己。</p>
    <div class="table">
      <div class="table-head">
        <span>用户</span><span>角色</span><span>状态</span><span>创建时间</span><span>操作</span>
      </div>
      <div v-for="user in users" :key="user.id" class="table-row">
        <span><strong>{{ user.display_name }}</strong><small>@{{ user.username }}</small></span>
        <span>
          <select v-model="user.role" :disabled="user.id === auth.user?.id" @change="update(user)">
            <option value="admin">管理员</option>
            <option value="user">测试员</option>
          </select>
        </span>
        <span><button class="mini-btn" :disabled="user.id === auth.user?.id" @click="toggleActive(user)">{{ user.is_active ? '启用' : '禁用' }}</button></span>
        <span>{{ user.created_at }}</span>
        <span><button class="danger-btn" :disabled="user.id === auth.user?.id" @click="remove(user.id)">删除</button></span>
      </div>
    </div>
    <p v-if="error" class="error-text">{{ error }}</p>
  </div>
</template>

<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { apiFetch } from '../api/client'
import { useAuthStore, type User } from '../stores/auth'

const auth = useAuthStore()
const users = ref<User[]>([])
const error = ref('')
async function load() { users.value = await apiFetch<User[]>('/api/users') }
async function update(user: User) {
  error.value = ''
  try { await apiFetch(`/api/users/${user.id}`, { method: 'PATCH', body: JSON.stringify({ role: user.role, is_active: user.is_active }) }) }
  catch (e) { error.value = e instanceof Error ? e.message : '更新失败'; await load() }
}
async function toggleActive(user: User) { user.is_active = !user.is_active; await update(user) }
async function remove(id: number) {
  if (!confirm('确认删除该用户？')) return
  error.value = ''
  try { await apiFetch(`/api/users/${id}`, { method: 'DELETE' }); await load() }
  catch (e) { error.value = e instanceof Error ? e.message : '删除失败' }
}
onMounted(load)
</script>
