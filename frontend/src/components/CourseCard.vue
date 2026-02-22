<template>
  <div class="card hover:shadow-md transition-shadow cursor-pointer group" @click="$emit('click')">
    <div class="flex items-start justify-between">
      <div class="flex-1 min-w-0">
        <h3 class="font-semibold text-gray-900 truncate group-hover:text-blue-700 transition-colors">
          {{ course.topic }}
        </h3>
        <div class="mt-1 flex items-center space-x-3 text-xs text-gray-500">
          <span>{{ formattedDate }}</span>
          <span>{{ course.iterations }} iteration{{ course.iterations !== 1 ? 's' : '' }}</span>
          <span v-if="course.estimated_cost_usd > 0">${{ course.estimated_cost_usd.toFixed(4) }}</span>
        </div>
      </div>
      <span :class="statusClass" class="ml-3 flex-shrink-0 text-xs px-2.5 py-1 rounded-full font-medium">
        {{ course.status }}
      </span>
    </div>

    <div v-if="course.course_content" class="mt-3 text-sm text-gray-500 line-clamp-2">
      {{ contentPreview }}
    </div>

    <div class="mt-3 flex items-center justify-between">
      <div class="flex items-center space-x-3 text-xs text-gray-400">
        <span v-if="course.input_tokens">{{ formatTokens(course.input_tokens + course.output_tokens) }} tokens</span>
      </div>
      <button
        v-if="showDelete"
        @click.stop="$emit('delete')"
        class="text-xs text-gray-400 hover:text-red-500 transition-colors opacity-0 group-hover:opacity-100"
      >
        Delete
      </button>
    </div>
  </div>
</template>

<script setup>
import { computed } from 'vue'

const props = defineProps({
  course: { type: Object, required: true },
  showDelete: { type: Boolean, default: true },
})

defineEmits(['click', 'delete'])

const statusClass = computed(() => ({
  'bg-green-100 text-green-700': props.course.status === 'completed',
  'bg-yellow-100 text-yellow-700': props.course.status === 'running',
  'bg-red-100 text-red-700': props.course.status === 'failed',
  'bg-gray-100 text-gray-600': props.course.status === 'pending',
}))

const formattedDate = computed(() => {
  return new Date(props.course.created_at).toLocaleDateString('en-US', {
    month: 'short',
    day: 'numeric',
    year: 'numeric',
  })
})

const contentPreview = computed(() => {
  if (!props.course.course_content) return ''
  // Strip markdown and get plain text preview
  return props.course.course_content.replace(/[#*`\[\]]/g, '').trim().slice(0, 120) + '...'
})

function formatTokens(n) {
  if (n >= 1000) return `${(n / 1000).toFixed(1)}k`
  return n.toString()
}
</script>
