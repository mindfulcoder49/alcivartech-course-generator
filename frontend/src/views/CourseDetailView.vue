<template>
  <div class="min-h-screen bg-gray-50">
    <!-- Loading -->
    <div v-if="loading" class="flex items-center justify-center h-64 text-gray-500">
      Loading course...
    </div>

    <!-- Error -->
    <div v-else-if="error" class="max-w-2xl mx-auto px-4 py-12">
      <div class="card bg-red-50 border-red-200">
        <p class="text-red-700">{{ error }}</p>
        <router-link to="/" class="btn-secondary mt-3 inline-block text-sm">Back to Dashboard</router-link>
      </div>
    </div>

    <!-- Course player -->
    <div v-else-if="course && sections.length">
      <!-- Top bar -->
      <div class="bg-white border-b border-gray-200 sticky top-0 z-20">
        <div class="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div class="flex items-center justify-between h-14">
            <div class="flex items-center space-x-4 min-w-0">
              <router-link to="/" class="text-sm text-blue-600 hover:underline whitespace-nowrap">&larr; Dashboard</router-link>
              <h1 class="text-sm font-semibold text-gray-900 truncate hidden sm:block">{{ course.topic }}</h1>
            </div>

            <!-- Progress -->
            <div class="flex items-center space-x-3">
              <div class="hidden sm:flex items-center space-x-2 text-xs text-gray-500">
                <span>{{ completedCount }}/{{ sections.length }} complete</span>
                <div class="w-24 bg-gray-200 rounded-full h-1.5">
                  <div
                    :style="{ width: progressPct + '%' }"
                    class="bg-blue-600 h-1.5 rounded-full transition-all duration-500"
                  ></div>
                </div>
              </div>
              <button @click="viewMode = viewMode === 'player' ? 'full' : 'player'" class="btn-secondary text-xs py-1 px-3">
                {{ viewMode === 'player' ? 'Full view' : 'Player view' }}
              </button>
              <button @click="copyContent" class="btn-secondary text-xs py-1 px-3">
                {{ copied ? 'Copied!' : 'Copy MD' }}
              </button>
            </div>
          </div>
        </div>
      </div>

      <!-- Full markdown view -->
      <div v-if="viewMode === 'full'" class="max-w-4xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
        <div class="card">
          <div class="prose max-w-none" v-html="fullRendered"></div>
        </div>
      </div>

      <!-- Player view -->
      <div v-else class="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-6">
        <div class="flex gap-6">

          <!-- Sidebar TOC -->
          <aside class="hidden lg:block w-64 flex-shrink-0">
            <div class="sticky top-20 card p-0 overflow-hidden">
              <div class="px-4 py-3 bg-gray-50 border-b border-gray-100">
                <div class="text-xs font-semibold text-gray-500 uppercase tracking-wide">Contents</div>
                <div class="mt-1 w-full bg-gray-200 rounded-full h-1">
                  <div
                    :style="{ width: progressPct + '%' }"
                    class="bg-blue-600 h-1 rounded-full transition-all"
                  ></div>
                </div>
                <div class="text-xs text-gray-400 mt-1">{{ completedCount }}/{{ sections.length }} sections</div>
              </div>
              <nav class="py-2 max-h-[calc(100vh-200px)] overflow-y-auto">
                <button
                  v-for="(section, i) in sections"
                  :key="i"
                  @click="goToSection(i)"
                  :class="[
                    'w-full text-left px-4 py-2.5 text-sm flex items-start space-x-2 transition-colors',
                    currentIndex === i
                      ? 'bg-blue-50 text-blue-700 font-medium border-l-2 border-blue-600'
                      : 'text-gray-600 hover:bg-gray-50 border-l-2 border-transparent'
                  ]"
                >
                  <span class="flex-shrink-0 mt-0.5">
                    <span v-if="completedSections.has(i)" class="text-green-500">✓</span>
                    <span v-else-if="currentIndex === i" class="text-blue-500">▶</span>
                    <span v-else class="text-gray-300">○</span>
                  </span>
                  <span class="leading-tight">{{ section.title }}</span>
                </button>
              </nav>
            </div>
          </aside>

          <!-- Main content -->
          <main class="flex-1 min-w-0">
            <!-- Mobile section selector -->
            <div class="lg:hidden mb-4">
              <select
                :value="currentIndex"
                @change="goToSection(Number($event.target.value))"
                class="input-field text-sm"
              >
                <option v-for="(section, i) in sections" :key="i" :value="i">
                  {{ completedSections.has(i) ? '✓ ' : '' }}{{ section.title }}
                </option>
              </select>
            </div>

            <!-- Section card -->
            <div class="card mb-4">
              <!-- Section header -->
              <div class="flex items-center justify-between mb-6 pb-4 border-b border-gray-100">
                <div>
                  <div class="text-xs font-medium text-blue-600 uppercase tracking-wide mb-1">
                    Section {{ currentIndex + 1 }} of {{ sections.length }}
                  </div>
                  <h2 class="text-xl font-bold text-gray-900">{{ currentSection.title }}</h2>
                </div>
                <span v-if="completedSections.has(currentIndex)" class="text-green-500 text-2xl">✓</span>
              </div>

              <!-- Quiz mode -->
              <div v-if="isQuizSection && quizItems.length">
                <div class="mb-4 p-3 bg-amber-50 border border-amber-200 rounded-lg text-sm text-amber-800">
                  <strong>Interactive Quiz</strong> — Test your understanding. Reveal answers when you're ready.
                </div>
                <div class="space-y-4">
                  <div
                    v-for="(item, qi) in quizItems"
                    :key="qi"
                    class="border border-gray-200 rounded-lg overflow-hidden"
                  >
                    <div class="p-4 bg-gray-50">
                      <div class="flex items-start space-x-3">
                        <span class="flex-shrink-0 w-6 h-6 bg-blue-600 text-white text-xs rounded-full flex items-center justify-center font-bold">
                          {{ qi + 1 }}
                        </span>
                        <div class="prose prose-sm max-w-none" v-html="item.questionHtml"></div>
                      </div>
                    </div>
                    <div v-if="item.answer">
                      <button
                        v-if="!revealedAnswers.has(qi)"
                        @click="revealedAnswers.add(qi); revealedAnswers = new Set(revealedAnswers)"
                        class="w-full px-4 py-2 text-sm text-blue-600 hover:bg-blue-50 transition-colors text-left font-medium"
                      >
                        Reveal answer ▾
                      </button>
                      <div v-else class="p-4 bg-green-50 border-t border-green-100">
                        <div class="text-xs font-semibold text-green-700 mb-1 uppercase tracking-wide">Answer</div>
                        <div class="prose prose-sm max-w-none text-green-900" v-html="item.answerHtml"></div>
                      </div>
                    </div>
                  </div>
                </div>
                <div class="mt-4 text-sm text-gray-500 text-right">
                  {{ revealedAnswers.size }}/{{ quizItems.length }} answers revealed
                </div>
              </div>

              <!-- Regular section content -->
              <div v-else class="prose max-w-none" v-html="currentSection.html"></div>
            </div>

            <!-- Navigation footer -->
            <div class="flex items-center justify-between">
              <button
                @click="prevSection"
                :disabled="currentIndex === 0"
                class="btn-secondary disabled:opacity-40 disabled:cursor-not-allowed"
              >
                ← Previous
              </button>

              <div class="flex items-center space-x-3">
                <button
                  v-if="!completedSections.has(currentIndex)"
                  @click="markComplete"
                  class="btn-primary"
                >
                  Mark Complete ✓
                </button>
                <button
                  v-else
                  @click="markIncomplete"
                  class="btn-secondary text-sm"
                >
                  Mark Incomplete
                </button>
              </div>

              <button
                @click="nextSection"
                :disabled="currentIndex === sections.length - 1"
                class="btn-primary disabled:opacity-40 disabled:cursor-not-allowed"
              >
                Next →
              </button>
            </div>

            <!-- Completion banner -->
            <div
              v-if="completedCount === sections.length"
              class="mt-6 p-4 bg-green-50 border border-green-200 rounded-xl text-center"
            >
              <div class="text-2xl mb-1">🎉</div>
              <div class="font-semibold text-green-800">Course Complete!</div>
              <p class="text-sm text-green-600 mt-1">You've finished all {{ sections.length }} sections.</p>
              <router-link to="/" class="btn-primary inline-block mt-3 text-sm">Back to Dashboard</router-link>
            </div>
          </main>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, watch } from 'vue'
import { useRoute } from 'vue-router'
import { marked } from 'marked'
import { useCoursesStore } from '../stores/courses.js'
import { useAuthStore } from '../stores/auth.js'

const route = useRoute()
const coursesStore = useCoursesStore()
const authStore = useAuthStore()

const course = ref(null)
const loading = ref(true)
const error = ref('')
const copied = ref(false)
const currentIndex = ref(0)
const completedSections = ref(new Set())
const viewMode = ref('player')
const revealedAnswers = ref(new Set())

// ── Persistence key ──────────────────────────────────────────────────────────
const storageKey = computed(() => `course-progress-${route.params.id}`)

function loadProgress() {
  try {
    const saved = JSON.parse(localStorage.getItem(storageKey.value) || '{}')
    currentIndex.value = saved.currentIndex ?? 0
    completedSections.value = new Set(saved.completed ?? [])
  } catch {}
}

function saveProgress() {
  localStorage.setItem(
    storageKey.value,
    JSON.stringify({
      currentIndex: currentIndex.value,
      completed: [...completedSections.value],
    })
  )
}

// ── Section parsing ───────────────────────────────────────────────────────────
function parseSections(markdown) {
  if (!markdown) return []

  const lines = markdown.split('\n')
  const result = []
  let currentTitle = 'Overview'
  let currentLines = []

  for (const line of lines) {
    const h2 = line.match(/^##\s+(.+)/)
    if (h2) {
      if (currentLines.length) {
        result.push({ title: currentTitle, raw: currentLines.join('\n') })
      }
      currentTitle = h2[1].trim()
      currentLines = []
    } else {
      currentLines.push(line)
    }
  }
  if (currentLines.length) {
    result.push({ title: currentTitle, raw: currentLines.join('\n') })
  }

  // If no H2 found, treat whole thing as one section
  if (result.length === 0) {
    return [{ title: course.value?.topic || 'Course Content', raw: markdown }]
  }

  return result.map((s) => ({ ...s, html: marked.parse(s.raw) }))
}

// ── Quiz parsing ──────────────────────────────────────────────────────────────
function parseQuizItems(raw) {
  // Split on numbered items: "1." "2." etc. at line start
  const blocks = raw.split(/\n(?=\d+\.\s)/).filter(Boolean)
  return blocks.map((block) => {
    // Split question from answer on "Answer:" or "**Answer" variations
    const answerMatch = block.match(/\*?\*?[Aa]nswer[:\*]+\*?\*?\s*/m)
    let questionRaw = block
    let answerRaw = ''
    if (answerMatch) {
      const idx = block.indexOf(answerMatch[0])
      questionRaw = block.slice(0, idx)
      answerRaw = block.slice(idx + answerMatch[0].length)
    }
    // Strip leading number from question
    questionRaw = questionRaw.replace(/^\d+\.\s*/, '')
    return {
      questionHtml: marked.parse(questionRaw.trim()),
      answer: answerRaw.trim(),
      answerHtml: marked.parse(answerRaw.trim()),
    }
  }).filter((item) => item.questionHtml)
}

// ── Computed ──────────────────────────────────────────────────────────────────
const sections = computed(() => parseSections(course.value?.course_content))

const currentSection = computed(() => sections.value[currentIndex.value] ?? { title: '', html: '', raw: '' })

const isQuizSection = computed(() =>
  /quiz/i.test(currentSection.value.title)
)

const quizItems = computed(() =>
  isQuizSection.value ? parseQuizItems(currentSection.value.raw) : []
)

const completedCount = computed(() => completedSections.value.size)

const progressPct = computed(() =>
  sections.value.length ? Math.round((completedCount.value / sections.value.length) * 100) : 0
)

const fullRendered = computed(() => marked.parse(course.value?.course_content ?? ''))

// ── Lifecycle ─────────────────────────────────────────────────────────────────
onMounted(async () => {
  try {
    if (authStore.isAuthenticated) {
      course.value = await coursesStore.fetchCourse(route.params.id)
    } else {
      const res = await fetch(`/api/v1/courses/${route.params.id}/public`)
      if (!res.ok) throw new Error('Course not found')
      course.value = await res.json()
    }
    loadProgress()
  } catch (e) {
    error.value = e.message
  } finally {
    loading.value = false
  }
})

// Reset quiz reveal when section changes
watch(currentIndex, () => {
  revealedAnswers.value = new Set()
})

// ── Actions ───────────────────────────────────────────────────────────────────
function goToSection(i) {
  currentIndex.value = i
  saveProgress()
  window.scrollTo({ top: 0, behavior: 'smooth' })
}

function nextSection() {
  if (currentIndex.value < sections.value.length - 1) {
    goToSection(currentIndex.value + 1)
  }
}

function prevSection() {
  if (currentIndex.value > 0) {
    goToSection(currentIndex.value - 1)
  }
}

function markComplete() {
  completedSections.value = new Set([...completedSections.value, currentIndex.value])
  saveProgress()
  if (currentIndex.value < sections.value.length - 1) {
    setTimeout(() => goToSection(currentIndex.value + 1), 400)
  }
}

function markIncomplete() {
  const next = new Set(completedSections.value)
  next.delete(currentIndex.value)
  completedSections.value = next
  saveProgress()
}

async function copyContent() {
  if (!course.value?.course_content) return
  await navigator.clipboard.writeText(course.value.course_content)
  copied.value = true
  setTimeout(() => (copied.value = false), 2000)
}
</script>
