import { defineStore } from 'pinia'
import { ref } from 'vue'
import { useAuthStore } from './auth.js'

const API_BASE = '/api/v1'

export const useCoursesStore = defineStore('courses', () => {
  const courses = ref([])
  const loading = ref(false)
  const generating = ref(false)
  const generationEvents = ref([])
  const currentCourseId = ref(null)
  const error = ref(null)

  function authHeaders() {
    const authStore = useAuthStore()
    return { Authorization: `Bearer ${authStore.token}` }
  }

  async function fetchCourses() {
    loading.value = true
    error.value = null
    try {
      const res = await fetch(`${API_BASE}/courses/`, {
        headers: authHeaders(),
      })
      if (!res.ok) throw new Error('Failed to fetch courses')
      courses.value = await res.json()
    } catch (e) {
      error.value = e.message
    } finally {
      loading.value = false
    }
  }

  async function fetchCourse(id) {
    const res = await fetch(`${API_BASE}/courses/${id}`, {
      headers: authHeaders(),
    })
    if (!res.ok) throw new Error('Course not found')
    return res.json()
  }

  async function deleteCourse(id) {
    const res = await fetch(`${API_BASE}/courses/${id}`, {
      method: 'DELETE',
      headers: authHeaders(),
    })
    if (!res.ok) throw new Error('Failed to delete course')
    courses.value = courses.value.filter((c) => c.id !== id)
  }

  async function generateCourse(topic, onEvent) {
    generating.value = true
    generationEvents.value = []
    currentCourseId.value = null
    error.value = null

    const authStore = useAuthStore()

    try {
      const response = await fetch(`${API_BASE}/courses/generate`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          Authorization: `Bearer ${authStore.token}`,
        },
        body: JSON.stringify({ topic }),
      })

      if (!response.ok) {
        const err = await response.json()
        throw new Error(err.detail || 'Generation failed')
      }

      const reader = response.body.getReader()
      const decoder = new TextDecoder()
      let buffer = ''

      while (true) {
        const { done, value } = await reader.read()
        if (done) break

        buffer += decoder.decode(value, { stream: true })
        const lines = buffer.split('\n')
        buffer = lines.pop() // keep incomplete line

        for (const line of lines) {
          if (line.startsWith('data: ')) {
            try {
              const eventData = JSON.parse(line.slice(6))
              generationEvents.value.push(eventData)
              if (onEvent) onEvent(eventData)

              if (eventData.type === 'start' && eventData.course_id) {
                currentCourseId.value = eventData.course_id
              }
              if (eventData.type === 'complete') {
                await fetchCourses()
              }
              if (eventData.type === 'error') {
                error.value = eventData.message
              }
            } catch {
              // ignore malformed SSE
            }
          }
        }
      }
    } catch (e) {
      error.value = e.message
      throw e
    } finally {
      generating.value = false
    }
  }

  return {
    courses,
    loading,
    generating,
    generationEvents,
    currentCourseId,
    error,
    fetchCourses,
    fetchCourse,
    deleteCourse,
    generateCourse,
  }
})
