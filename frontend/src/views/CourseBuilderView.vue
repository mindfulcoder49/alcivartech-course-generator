<template>
  <div class="max-w-4xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
    <div class="mb-6">
      <h1 class="text-2xl font-bold text-gray-900">Build a Course</h1>
      <p class="text-gray-500 mt-1">
        Enter a topic and watch AI agents research, evaluate, and create a comprehensive course
      </p>
    </div>

    <!-- Input form (only when not generating) -->
    <div v-if="!coursesStore.generating && !isComplete" class="card mb-6">
      <form @submit.prevent="startGeneration">
        <label class="block text-sm font-medium text-gray-700 mb-2">Course Topic</label>
        <div class="flex space-x-3">
          <input
            v-model="topic"
            type="text"
            class="input-field flex-1"
            placeholder="e.g., Introduction to Quantum Computing"
            required
            :disabled="coursesStore.generating"
          />
          <button type="submit" class="btn-primary whitespace-nowrap" :disabled="!topic.trim()">
            Generate Course
          </button>
        </div>
        <div class="mt-3 flex flex-wrap gap-2">
          <button
            v-for="suggestion in suggestions"
            :key="suggestion"
            type="button"
            @click="topic = suggestion"
            class="text-xs px-3 py-1 bg-gray-100 hover:bg-blue-50 hover:text-blue-700 text-gray-600 rounded-full transition-colors"
          >
            {{ suggestion }}
          </button>
        </div>
      </form>
    </div>

    <!-- Generation in progress -->
    <div v-if="coursesStore.generating || isComplete">
      <div class="card mb-6">
        <div class="flex items-center justify-between mb-4">
          <div>
            <h2 class="font-semibold text-gray-900">Generating: "{{ currentTopic }}"</h2>
            <p class="text-sm text-gray-500 mt-0.5">{{ statusText }}</p>
          </div>
          <div v-if="isComplete" class="flex space-x-2">
            <button @click="reset" class="btn-secondary text-sm">Build Another</button>
            <router-link
              v-if="coursesStore.currentCourseId"
              :to="`/courses/${coursesStore.currentCourseId}`"
              class="btn-primary text-sm"
            >
              View Course
            </router-link>
          </div>
        </div>

        <!-- Progress bar -->
        <div class="w-full bg-gray-200 rounded-full h-2 mb-4">
          <div
            :style="{ width: progressPct + '%' }"
            class="bg-blue-600 h-2 rounded-full transition-all duration-500"
          ></div>
        </div>

        <AgentProgress
          :events="coursesStore.generationEvents"
          :is-generating="coursesStore.generating"
        />
      </div>

      <!-- Error state -->
      <div v-if="hasError" class="card bg-red-50 border-red-200">
        <h3 class="font-medium text-red-800">Generation Failed</h3>
        <p class="text-sm text-red-600 mt-1">{{ coursesStore.error }}</p>
        <button @click="reset" class="btn-secondary mt-3 text-sm">Try Again</button>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed } from 'vue'
import { useCoursesStore } from '../stores/courses.js'
import AgentProgress from '../components/AgentProgress.vue'

const coursesStore = useCoursesStore()
const topic = ref('')
const currentTopic = ref('')

const suggestions = [
  'Introduction to Quantum Computing',
  'Machine Learning Fundamentals',
  'The Renaissance Period',
  'Climate Change Science',
  'Blockchain Technology',
  'Ancient Roman History',
]

const isComplete = computed(() =>
  coursesStore.generationEvents.some((e) => e.type === 'complete' || e.type === 'error')
)

const hasError = computed(() =>
  coursesStore.generationEvents.some((e) => e.type === 'error')
)

const progressPct = computed(() => {
  if (isComplete.value) return 100
  const events = coursesStore.generationEvents
  const agentStarts = events.filter((e) => e.type === 'agent_start').length
  return Math.min(agentStarts * 15 + events.filter((e) => e.type === 'tool_call').length * 5, 90)
})

const statusText = computed(() => {
  if (hasError.value) return 'Generation failed'
  if (isComplete.value) return 'Course generation complete!'
  const lastEvent = coursesStore.generationEvents.slice(-1)[0]
  return lastEvent?.message || 'Starting...'
})

async function startGeneration() {
  if (!topic.value.trim()) return
  currentTopic.value = topic.value
  await coursesStore.generateCourse(topic.value)
}

function reset() {
  topic.value = ''
  currentTopic.value = ''
  coursesStore.generationEvents = []
  coursesStore.currentCourseId = null
  coursesStore.error = null
}
</script>
