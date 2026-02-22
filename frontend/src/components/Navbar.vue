<template>
  <nav class="bg-white border-b border-gray-200 shadow-sm">
    <div class="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
      <div class="flex justify-between items-center h-16">
        <!-- Logo -->
        <router-link to="/" class="flex items-center space-x-2 text-blue-700 font-bold text-lg">
          <span class="text-2xl">📚</span>
          <span>Course Creator</span>
        </router-link>

        <!-- Nav links (always visible) -->
        <div class="flex items-center space-x-1">
          <router-link
            to="/"
            class="px-3 py-2 rounded-md text-sm font-medium text-gray-600 hover:text-blue-700 hover:bg-blue-50 transition-colors"
            active-class="text-blue-700 bg-blue-50"
          >
            Courses
          </router-link>
          <router-link
            to="/how-it-works"
            class="px-3 py-2 rounded-md text-sm font-medium text-gray-600 hover:text-blue-700 hover:bg-blue-50 transition-colors"
            active-class="text-blue-700 bg-blue-50"
          >
            How It Works
          </router-link>
          <router-link
            to="/cost"
            class="px-3 py-2 rounded-md text-sm font-medium text-gray-600 hover:text-blue-700 hover:bg-blue-50 transition-colors"
            active-class="text-blue-700 bg-blue-50"
          >
            Pricing
          </router-link>

          <!-- Authenticated-only links -->
          <template v-if="authStore.isAuthenticated">
            <router-link
              to="/build"
              class="px-3 py-2 rounded-md text-sm font-medium text-gray-600 hover:text-blue-700 hover:bg-blue-50 transition-colors"
              active-class="text-blue-700 bg-blue-50"
            >
              Build Course
            </router-link>
            <router-link
              v-if="authStore.user?.is_admin"
              to="/admin"
              class="px-3 py-2 rounded-md text-sm font-medium text-gray-600 hover:text-blue-700 hover:bg-blue-50 transition-colors"
              active-class="text-blue-700 bg-blue-50"
            >
              Admin
            </router-link>

            <!-- User menu -->
            <div class="ml-3 flex items-center space-x-2">
              <span class="text-sm text-gray-500">{{ authStore.user?.username }}</span>
              <span v-if="authStore.user?.is_admin" class="text-xs bg-blue-100 text-blue-700 px-2 py-0.5 rounded-full font-medium">
                Admin
              </span>
              <button
                @click="logout"
                class="text-sm text-gray-500 hover:text-red-600 px-2 py-1 rounded transition-colors"
              >
                Sign out
              </button>
            </div>
          </template>

          <router-link v-else to="/login" class="ml-2 btn-primary text-sm">
            Sign in
          </router-link>
        </div>
      </div>
    </div>
  </nav>
</template>

<script setup>
import { useAuthStore } from '../stores/auth.js'
import { useRouter } from 'vue-router'

const authStore = useAuthStore()
const router = useRouter()

function logout() {
  authStore.logout()
  router.push('/login')
}
</script>
