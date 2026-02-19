<template>
  <div class="min-h-screen flex items-center justify-center bg-gradient-to-br from-blue-50 to-indigo-100 px-4">
    <div class="w-full max-w-md">
      <div class="text-center mb-8">
        <span class="text-5xl">📚</span>
        <h1 class="mt-3 text-3xl font-bold text-gray-900">Course Creator</h1>
        <p class="mt-1 text-gray-500">AI-powered courses with LangGraph + Claude</p>
      </div>

      <div class="card">
        <!-- Tab toggle -->
        <div class="flex rounded-lg bg-gray-100 p-1 mb-6">
          <button
            @click="mode = 'login'"
            :class="mode === 'login' ? 'bg-white shadow-sm text-gray-900' : 'text-gray-500'"
            class="flex-1 py-2 text-sm font-medium rounded-md transition-all"
          >
            Sign In
          </button>
          <button
            @click="mode = 'register'"
            :class="mode === 'register' ? 'bg-white shadow-sm text-gray-900' : 'text-gray-500'"
            class="flex-1 py-2 text-sm font-medium rounded-md transition-all"
          >
            Register
          </button>
        </div>

        <!-- Login form -->
        <form v-if="mode === 'login'" @submit.prevent="handleLogin" class="space-y-4">
          <div>
            <label class="block text-sm font-medium text-gray-700 mb-1">Username</label>
            <input v-model="loginForm.username" type="text" class="input-field" required autocomplete="username" />
          </div>
          <div>
            <label class="block text-sm font-medium text-gray-700 mb-1">Password</label>
            <input v-model="loginForm.password" type="password" class="input-field" required autocomplete="current-password" />
          </div>
          <div v-if="errorMsg" class="text-red-600 text-sm bg-red-50 p-3 rounded-lg">
            {{ errorMsg }}
          </div>
          <button type="submit" class="btn-primary w-full" :disabled="loading">
            {{ loading ? 'Signing in...' : 'Sign In' }}
          </button>
        </form>

        <!-- Register form -->
        <form v-else @submit.prevent="handleRegister" class="space-y-4">
          <div>
            <label class="block text-sm font-medium text-gray-700 mb-1">Email</label>
            <input v-model="regForm.email" type="email" class="input-field" required autocomplete="email" />
          </div>
          <div>
            <label class="block text-sm font-medium text-gray-700 mb-1">Username</label>
            <input v-model="regForm.username" type="text" class="input-field" required autocomplete="username" />
          </div>
          <div>
            <label class="block text-sm font-medium text-gray-700 mb-1">Password</label>
            <input v-model="regForm.password" type="password" class="input-field" required minlength="8" autocomplete="new-password" />
          </div>
          <div v-if="errorMsg" class="text-red-600 text-sm bg-red-50 p-3 rounded-lg">
            {{ errorMsg }}
          </div>
          <p v-if="successMsg" class="text-green-600 text-sm bg-green-50 p-3 rounded-lg">
            {{ successMsg }}
          </p>
          <button type="submit" class="btn-primary w-full" :disabled="loading">
            {{ loading ? 'Creating account...' : 'Create Account' }}
          </button>
          <p class="text-xs text-gray-500 text-center">First user registered becomes admin</p>
        </form>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { useAuthStore } from '../stores/auth.js'

const router = useRouter()
const route = useRoute()
const authStore = useAuthStore()

const mode = ref('login')
const loading = ref(false)
const errorMsg = ref('')
const successMsg = ref('')

const loginForm = ref({ username: '', password: '' })
const regForm = ref({ email: '', username: '', password: '' })

async function handleLogin() {
  errorMsg.value = ''
  loading.value = true
  try {
    await authStore.login(loginForm.value.username, loginForm.value.password)
    const redirect = route.query.redirect || '/'
    router.push(redirect)
  } catch (e) {
    errorMsg.value = e.message
  } finally {
    loading.value = false
  }
}

async function handleRegister() {
  errorMsg.value = ''
  successMsg.value = ''
  loading.value = true
  try {
    await authStore.register(regForm.value.email, regForm.value.username, regForm.value.password)
    successMsg.value = 'Account created! Signing you in...'
    await authStore.login(regForm.value.username, regForm.value.password)
    router.push('/')
  } catch (e) {
    errorMsg.value = e.message
  } finally {
    loading.value = false
  }
}
</script>
