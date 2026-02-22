<template>
  <div class="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">

    <!-- Hero for guests -->
    <div v-if="!authStore.isAuthenticated" class="text-center py-12 mb-10 bg-gradient-to-br from-blue-50 to-indigo-50 rounded-2xl border border-blue-100">
      <h1 class="text-4xl font-bold text-gray-900 mb-3">AI-Generated Courses</h1>
      <p class="text-lg text-gray-600 mb-6 max-w-xl mx-auto">
        Browse courses built by our multi-agent AI. Sign in to create your own in minutes.
      </p>
      <router-link to="/login" class="btn-primary text-base px-6 py-2.5">
        Sign in to create a course
      </router-link>
    </div>

    <!-- Authenticated header -->
    <div v-else class="flex items-center justify-between mb-8">
      <div>
        <h1 class="text-2xl font-bold text-gray-900">All Courses</h1>
        <p class="text-gray-500 mt-1">Welcome back, {{ authStore.user?.username }}</p>
      </div>
      <router-link to="/build" class="btn-primary">
        + New Course
      </router-link>
    </div>

    <!-- Course list -->
    <div v-if="loading" class="text-center py-12 text-gray-500">
      Loading courses...
    </div>

    <div v-else-if="courses.length === 0" class="card text-center py-12">
      <span class="text-5xl">📝</span>
      <h3 class="mt-4 text-lg font-medium text-gray-900">No courses yet</h3>
      <p v-if="authStore.isAuthenticated" class="mt-2 text-gray-500">Build the first AI-generated course</p>
      <p v-else class="mt-2 text-gray-500">Sign in to create the first course</p>
      <router-link v-if="authStore.isAuthenticated" to="/build" class="btn-primary mt-4 inline-block">
        Build a Course
      </router-link>
      <router-link v-else to="/login" class="btn-primary mt-4 inline-block">
        Sign in
      </router-link>
    </div>

    <div v-else>
      <div class="flex items-center justify-between mb-4">
        <h2 class="text-lg font-semibold text-gray-900">{{ courses.length }} course{{ courses.length !== 1 ? 's' : '' }}</h2>
        <router-link v-if="authStore.isAuthenticated" to="/build" class="text-sm text-blue-600 hover:underline">
          + New Course
        </router-link>
      </div>
      <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
        <CourseCard
          v-for="course in courses"
          :key="course.id"
          :course="course"
          :show-delete="false"
          @click="viewCourse(course.id)"
        />
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '../stores/auth.js'
import CourseCard from '../components/CourseCard.vue'

const authStore = useAuthStore()
const router = useRouter()

const courses = ref([])
const loading = ref(true)

onMounted(async () => {
  try {
    const res = await fetch('/api/v1/courses/public')
    if (!res.ok) throw new Error('Failed to load courses')
    courses.value = await res.json()
  } catch {
    courses.value = []
  } finally {
    loading.value = false
  }
})

function viewCourse(id) {
  router.push(`/courses/${id}`)
}
</script>
