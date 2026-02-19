<template>
  <div class="space-y-2">
    <div
      v-for="(event, index) in displayEvents"
      :key="index"
      :class="eventClass(event)"
      class="flex items-start space-x-3 p-3 rounded-lg text-sm transition-all"
    >
      <span class="text-lg flex-shrink-0 mt-0.5">{{ eventIcon(event) }}</span>
      <div class="flex-1 min-w-0">
        <div class="flex items-center space-x-2">
          <span class="font-medium capitalize">{{ eventLabel(event) }}</span>
          <span v-if="event.agent" class="text-xs px-2 py-0.5 rounded-full bg-white bg-opacity-60 font-mono">
            {{ event.agent }}
          </span>
          <span v-if="event.type === 'judge_result'" :class="verdictClass(event.status)" class="text-xs px-2 py-0.5 rounded-full font-bold">
            {{ event.status?.toUpperCase() }}
          </span>
        </div>
        <p class="text-xs mt-0.5 opacity-80 truncate">{{ event.message }}</p>
        <p v-if="event.type === 'judge_result' && event.feedback" class="text-xs mt-1 opacity-70 line-clamp-2">
          {{ event.feedback }}
        </p>
        <p v-if="event.type === 'tool_call' && event.input" class="text-xs mt-1 opacity-70 font-mono">
          Query: {{ event.input }}
        </p>
      </div>
    </div>

    <!-- Streaming content preview -->
    <div v-if="streamBuffer" class="p-3 rounded-lg bg-blue-50 border border-blue-100 text-sm">
      <span class="font-medium text-blue-700">Building course...</span>
      <p class="text-xs text-blue-600 mt-1 line-clamp-3 font-mono">{{ streamBuffer }}</p>
    </div>

    <!-- Loading spinner for active generation -->
    <div v-if="isGenerating && !isComplete" class="flex items-center space-x-2 text-sm text-gray-500 p-3">
      <svg class="animate-spin h-4 w-4 text-blue-500" xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24">
        <circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4"></circle>
        <path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z"></path>
      </svg>
      <span>Processing...</span>
    </div>
  </div>
</template>

<script setup>
import { computed, ref, watch } from 'vue'

const props = defineProps({
  events: { type: Array, default: () => [] },
  isGenerating: { type: Boolean, default: false },
})

const streamBuffer = ref('')
const isComplete = computed(() =>
  props.events.some((e) => e.type === 'complete' || e.type === 'error')
)

// Accumulate streaming content
watch(
  () => props.events,
  (events) => {
    const streamEvents = events.filter((e) => e.type === 'content_stream')
    streamBuffer.value = streamEvents.map((e) => e.delta || '').join('')
    if (isComplete.value) streamBuffer.value = ''
  },
  { deep: true }
)

// Only show non-streaming events in the timeline
const displayEvents = computed(() =>
  props.events.filter((e) => e.type !== 'content_stream')
)

function eventIcon(event) {
  const icons = {
    start: '🚀',
    agent_start: '🤖',
    agent_end: '✅',
    tool_call: '🔍',
    tool_result: '📄',
    judge_result: event.status === 'pass' ? '✅' : '🔄',
    loop_iteration: '🔁',
    complete: '🎉',
    error: '❌',
  }
  return icons[event.type] || '•'
}

function eventLabel(event) {
  const labels = {
    start: 'Starting',
    agent_start: `${event.agent || 'Agent'} started`,
    agent_end: `${event.agent || 'Agent'} finished`,
    tool_call: 'Wikipedia search',
    tool_result: 'Search result',
    judge_result: `Judge verdict (iteration ${event.iteration || '?'})`,
    loop_iteration: 'New iteration',
    complete: 'Complete!',
    error: 'Error',
  }
  return labels[event.type] || event.type
}

function eventClass(event) {
  const classes = {
    start: 'bg-blue-50 border border-blue-100 text-blue-800',
    agent_start: 'bg-purple-50 border border-purple-100 text-purple-800',
    agent_end: 'bg-green-50 border border-green-100 text-green-800',
    tool_call: 'bg-yellow-50 border border-yellow-100 text-yellow-800',
    tool_result: 'bg-gray-50 border border-gray-100 text-gray-700',
    judge_result:
      event.status === 'pass'
        ? 'bg-green-50 border border-green-200 text-green-800'
        : 'bg-orange-50 border border-orange-200 text-orange-800',
    complete: 'bg-green-50 border border-green-200 text-green-800 font-medium',
    error: 'bg-red-50 border border-red-200 text-red-800',
  }
  return classes[event.type] || 'bg-gray-50 border border-gray-100 text-gray-700'
}

function verdictClass(status) {
  return status === 'pass'
    ? 'bg-green-200 text-green-800'
    : 'bg-orange-200 text-orange-800'
}
</script>
