<template>
  <div class="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
    <!-- Header -->
    <div class="flex items-center justify-between mb-8">
      <div>
        <h1 class="text-2xl font-bold text-gray-900">Dashboard</h1>
        <p class="text-gray-500 mt-1">Welcome back, {{ authStore.user?.username }}</p>
      </div>
      <router-link to="/build" class="btn-primary">
        + New Course
      </router-link>
    </div>

    <!-- Stats row -->
    <div class="grid grid-cols-2 sm:grid-cols-4 gap-4 mb-8">
      <div class="card text-center">
        <div class="text-3xl font-bold text-blue-600">{{ stats.total }}</div>
        <div class="text-sm text-gray-500 mt-1">Total Courses</div>
      </div>
      <div class="card text-center">
        <div class="text-3xl font-bold text-green-600">{{ stats.completed }}</div>
        <div class="text-sm text-gray-500 mt-1">Completed</div>
      </div>
      <div class="card text-center">
        <div class="text-3xl font-bold text-yellow-600">{{ stats.running }}</div>
        <div class="text-sm text-gray-500 mt-1">Running</div>
      </div>
      <div class="card text-center">
        <div class="text-3xl font-bold text-purple-600">${{ stats.totalCost }}</div>
        <div class="text-sm text-gray-500 mt-1">Total Cost</div>
      </div>
    </div>

    <!-- Course list -->
    <div v-if="coursesStore.loading" class="text-center py-12 text-gray-500">
      Loading courses...
    </div>

    <div v-else-if="coursesStore.courses.length === 0" class="card text-center py-12">
      <span class="text-5xl">📝</span>
      <h3 class="mt-4 text-lg font-medium text-gray-900">No courses yet</h3>
      <p class="mt-2 text-gray-500">Build your first AI-generated course</p>
      <router-link to="/build" class="btn-primary mt-4 inline-block">
        Build a Course
      </router-link>
    </div>

    <div v-else>
      <h2 class="text-lg font-semibold text-gray-900 mb-4">Your Courses</h2>
      <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
        <CourseCard
          v-for="course in coursesStore.courses"
          :key="course.id"
          :course="course"
          @click="viewCourse(course.id)"
          @delete="deleteCourse(course.id)"
        />
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '../stores/auth.js'
import { useCoursesStore } from '../stores/courses.js'
import CourseCard from '../components/CourseCard.vue'

const authStore = useAuthStore()
const coursesStore = useCoursesStore()
const router = useRouter()

const stats = computed(() => {
  const courses = coursesStore.courses
  return {
    total: courses.length,
    completed: courses.filter((c) => c.status === 'completed').length,
    running: courses.filter((c) => c.status === 'running').length,
    totalCost: courses.reduce((sum, c) => sum + (c.estimated_cost_usd || 0), 0).toFixed(3),
  }
})

onMounted(() => {
  coursesStore.fetchCourses()
})

function viewCourse(id) {
  router.push(`/courses/${id}`)
}

async function deleteCourse(id) {
  if (confirm('Delete this course?')) {
    await coursesStore.deleteCourse(id)
  }
}
</script>
