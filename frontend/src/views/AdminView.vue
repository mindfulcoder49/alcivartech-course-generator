<template>
  <div class="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
    <h1 class="text-2xl font-bold text-gray-900 mb-6">Admin Dashboard</h1>

    <!-- Stats -->
    <div v-if="stats" class="grid grid-cols-2 sm:grid-cols-4 gap-4 mb-8">
      <div class="card text-center">
        <div class="text-3xl font-bold text-blue-600">{{ stats.total_users }}</div>
        <div class="text-sm text-gray-500 mt-1">Users</div>
      </div>
      <div class="card text-center">
        <div class="text-3xl font-bold text-green-600">{{ stats.completed_courses }}</div>
        <div class="text-sm text-gray-500 mt-1">Completed Courses</div>
      </div>
      <div class="card text-center">
        <div class="text-3xl font-bold text-purple-600">{{ formatNum(stats.total_input_tokens + stats.total_output_tokens) }}</div>
        <div class="text-sm text-gray-500 mt-1">Total Tokens</div>
      </div>
      <div class="card text-center">
        <div class="text-3xl font-bold text-yellow-600">${{ stats.total_cost_usd.toFixed(3) }}</div>
        <div class="text-sm text-gray-500 mt-1">Total Cost</div>
      </div>
    </div>

    <!-- Tabs -->
    <div class="flex space-x-1 bg-gray-100 p-1 rounded-lg mb-6 w-fit">
      <button
        v-for="tab in ['users', 'logs']"
        :key="tab"
        @click="activeTab = tab"
        :class="activeTab === tab ? 'bg-white shadow-sm text-gray-900' : 'text-gray-500'"
        class="px-4 py-2 text-sm font-medium rounded-md capitalize transition-all"
      >
        {{ tab }}
      </button>
      <button
        @click="router.push('/admin/eval')"
        class="px-4 py-2 text-sm font-medium rounded-md text-purple-600 hover:bg-white transition-all"
      >
        Evaluation
      </button>
    </div>

    <!-- Users tab -->
    <div v-if="activeTab === 'users'" class="card">
      <div class="flex items-center justify-between mb-4">
        <h2 class="font-semibold text-gray-900">Users ({{ users.length }})</h2>
        <button @click="loadUsers" class="text-sm text-blue-600 hover:underline">Refresh</button>
      </div>
      <div class="overflow-x-auto">
        <table class="w-full text-sm">
          <thead>
            <tr class="border-b border-gray-200">
              <th class="text-left py-3 px-4 font-medium text-gray-600">Username</th>
              <th class="text-left py-3 px-4 font-medium text-gray-600">Email</th>
              <th class="text-left py-3 px-4 font-medium text-gray-600">Courses</th>
              <th class="text-left py-3 px-4 font-medium text-gray-600">Joined</th>
              <th class="text-left py-3 px-4 font-medium text-gray-600">Role</th>
              <th class="text-left py-3 px-4 font-medium text-gray-600">Actions</th>
            </tr>
          </thead>
          <tbody>
            <tr
              v-for="user in users"
              :key="user.id"
              class="border-b border-gray-100 hover:bg-gray-50"
            >
              <td class="py-3 px-4 font-medium">{{ user.username }}</td>
              <td class="py-3 px-4 text-gray-500">{{ user.email }}</td>
              <td class="py-3 px-4">{{ user.course_count }}</td>
              <td class="py-3 px-4 text-gray-500">{{ formatDate(user.created_at) }}</td>
              <td class="py-3 px-4">
                <span
                  :class="user.is_admin ? 'bg-blue-100 text-blue-700' : 'bg-gray-100 text-gray-600'"
                  class="px-2 py-0.5 rounded-full text-xs font-medium"
                >
                  {{ user.is_admin ? 'Admin' : 'User' }}
                </span>
              </td>
              <td class="py-3 px-4">
                <div class="flex space-x-2">
                  <button
                    v-if="user.id !== authStore.user?.id"
                    @click="toggleAdmin(user.id)"
                    class="text-xs text-blue-600 hover:underline"
                  >
                    {{ user.is_admin ? 'Remove admin' : 'Make admin' }}
                  </button>
                  <button
                    v-if="user.id !== authStore.user?.id"
                    @click="deleteUser(user.id, user.username)"
                    class="text-xs text-red-500 hover:underline"
                  >
                    Delete
                  </button>
                </div>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>

    <!-- Logs tab -->
    <div v-else-if="activeTab === 'logs'" class="card">
      <div class="flex items-center justify-between mb-4">
        <h2 class="font-semibold text-gray-900">Agent Logs</h2>
        <button @click="loadLogs" class="text-sm text-blue-600 hover:underline">Refresh</button>
      </div>
      <div class="bg-gray-900 rounded-lg p-4 font-mono text-xs overflow-y-auto max-h-96">
        <div v-if="logs.length === 0" class="text-gray-500">No logs yet.</div>
        <div
          v-for="log in logs"
          :key="log.id"
          :class="logClass(log.level)"
          class="mb-1 leading-relaxed"
        >
          <span class="text-gray-500">{{ formatTime(log.timestamp) }}</span>
          <span class="text-blue-400 ml-2">[{{ log.agent }}]</span>
          <span class="ml-2">{{ log.message }}</span>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '../stores/auth.js'

const authStore = useAuthStore()
const router = useRouter()
const activeTab = ref('users')
const users = ref([])
const logs = ref([])
const stats = ref(null)

function authHeaders() {
  return { Authorization: `Bearer ${authStore.token}` }
}

async function loadStats() {
  const res = await fetch('/api/v1/admin/stats', { headers: authHeaders() })
  if (res.ok) stats.value = await res.json()
}

async function loadUsers() {
  const res = await fetch('/api/v1/admin/users', { headers: authHeaders() })
  if (res.ok) users.value = await res.json()
}

async function loadLogs() {
  const res = await fetch('/api/v1/admin/logs?limit=200', { headers: authHeaders() })
  if (res.ok) logs.value = await res.json()
}

async function toggleAdmin(userId) {
  const res = await fetch(`/api/v1/admin/users/${userId}/toggle-admin`, {
    method: 'PATCH',
    headers: authHeaders(),
  })
  if (res.ok) {
    const updated = await res.json()
    const idx = users.value.findIndex((u) => u.id === userId)
    if (idx !== -1) users.value[idx] = updated
  }
}

async function deleteUser(userId, username) {
  if (!confirm(`Delete user "${username}"? This also deletes their courses.`)) return
  const res = await fetch(`/api/v1/admin/users/${userId}`, {
    method: 'DELETE',
    headers: authHeaders(),
  })
  if (res.ok) {
    users.value = users.value.filter((u) => u.id !== userId)
    await loadStats()
  }
}

function formatDate(dt) {
  return new Date(dt).toLocaleDateString()
}

function formatTime(dt) {
  return new Date(dt).toLocaleTimeString()
}

function formatNum(n) {
  return n >= 1000 ? `${(n / 1000).toFixed(1)}k` : String(n)
}

function logClass(level) {
  return {
    'text-red-400': level === 'error',
    'text-yellow-400': level === 'warning',
    'text-green-400': level === 'info',
    'text-gray-300': level === 'debug',
  }
}

onMounted(() => {
  loadStats()
  loadUsers()
  loadLogs()
})
</script>
