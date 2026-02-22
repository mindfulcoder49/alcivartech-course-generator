import { defineStore } from 'pinia'
import { ref, computed } from 'vue'

const API_BASE = '/api/v1'

export const useAuthStore = defineStore('auth', () => {
  const user = ref(JSON.parse(localStorage.getItem('user') || 'null'))
  const token = ref(localStorage.getItem('token') || null)
  const initialized = ref(false)

  const isAuthenticated = computed(() => !!token.value && !!user.value)

  function setAuth(userData, tokenValue) {
    user.value = userData
    token.value = tokenValue
    localStorage.setItem('user', JSON.stringify(userData))
    localStorage.setItem('token', tokenValue)
  }

  function clearAuth() {
    user.value = null
    token.value = null
    localStorage.removeItem('user')
    localStorage.removeItem('token')
  }

  async function register(email, username, password) {
    const res = await fetch(`${API_BASE}/auth/register`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ email, username, password }),
    })
    if (!res.ok) {
      const err = await res.json()
      throw new Error(err.detail || 'Registration failed')
    }
    return res.json()
  }

  async function login(username, password) {
    const formData = new FormData()
    formData.append('username', username)
    formData.append('password', password)

    const res = await fetch(`${API_BASE}/auth/login`, {
      method: 'POST',
      body: formData,
    })
    if (!res.ok) {
      const err = await res.json()
      throw new Error(err.detail || 'Login failed')
    }
    const data = await res.json()
    setAuth(data.user, data.access_token)
    return data
  }

  async function fetchMe() {
    if (!token.value) {
      initialized.value = true
      return null
    }
    const res = await fetch(`${API_BASE}/auth/me`, {
      headers: { Authorization: `Bearer ${token.value}` },
    })
    if (!res.ok) {
      clearAuth()
      initialized.value = true
      return null
    }
    const userData = await res.json()
    user.value = userData
    localStorage.setItem('user', JSON.stringify(userData))
    initialized.value = true
    return userData
  }

  function logout() {
    clearAuth()
  }

  return { user, token, isAuthenticated, initialized, register, login, logout, fetchMe }
})
