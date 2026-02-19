<template>
  <div class="max-w-5xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
    <!-- Header -->
    <div class="flex items-center gap-3 mb-6">
      <button @click="$router.push('/admin/eval')" class="text-gray-400 hover:text-gray-600 text-sm">← Back</button>
      <h1 class="text-xl font-bold text-gray-900">Eval Run <span class="text-gray-400 font-normal">{{ runId.slice(0, 8) }}…</span></h1>
      <span v-if="run" :class="statusBadge(run.status)" class="px-2 py-0.5 rounded-full text-xs font-medium">
        {{ run.status }}
      </span>
    </div>

    <!-- Summary card -->
    <div v-if="run" class="card mb-6">
      <div class="grid grid-cols-2 sm:grid-cols-4 gap-4">
        <div class="text-center">
          <div class="text-2xl font-bold" :class="run.actual_avg_score !== null ? scoreColor(run.actual_avg_score) : 'text-gray-400'">
            {{ run.actual_avg_score !== null ? run.actual_avg_score.toFixed(1) : '—' }}
          </div>
          <div class="text-xs text-gray-500 mt-1">Avg Combined Score / 10</div>
        </div>
        <div class="text-center">
          <div class="text-2xl font-bold text-gray-700">{{ run.threshold_score }}</div>
          <div class="text-xs text-gray-500 mt-1">Threshold</div>
        </div>
        <div class="text-center">
          <div class="text-2xl font-bold" :class="run.passed_threshold === true ? 'text-green-600' : run.passed_threshold === false ? 'text-red-600' : 'text-gray-400'">
            {{ run.passed_threshold === true ? 'PASS' : run.passed_threshold === false ? 'FAIL' : '—' }}
          </div>
          <div class="text-xs text-gray-500 mt-1">Gate Result</div>
        </div>
        <div class="text-center">
          <div class="text-2xl font-bold text-gray-700">{{ results.length }}</div>
          <div class="text-xs text-gray-500 mt-1">Cases Run</div>
        </div>
      </div>

      <!-- Hallucination summary row (full_pipeline / content_builder runs) -->
      <div v-if="hasHallucinationData" class="mt-4 p-3 bg-amber-50 rounded-lg border border-amber-100">
        <div class="flex items-center gap-2 mb-2">
          <span class="text-sm font-semibold text-amber-800">Hallucination Analysis</span>
          <span class="text-xs text-amber-600">(combined score = content 60% + grounding 40%)</span>
        </div>
        <div class="grid grid-cols-3 gap-3 text-center">
          <div>
            <div class="text-lg font-bold" :class="scoreColor(avgContentScore)">{{ avgContentScore.toFixed(1) }}</div>
            <div class="text-xs text-gray-500">Avg Content Quality</div>
          </div>
          <div>
            <div class="text-lg font-bold" :class="scoreColor(avgHallucinationScore)">{{ avgHallucinationScore.toFixed(1) }}</div>
            <div class="text-xs text-gray-500">Avg Research Grounding</div>
          </div>
          <div>
            <div class="text-lg font-bold text-red-600">{{ totalFlagCount }}</div>
            <div class="text-xs text-gray-500">Total Unsupported Claims</div>
          </div>
        </div>
      </div>

      <!-- Progress bar during run -->
      <div v-if="run.status === 'running' && totalCases > 0" class="mt-4">
        <div class="flex justify-between text-xs text-gray-500 mb-1">
          <span>Progress</span>
          <span>{{ completedCount }} / {{ totalCases }}</span>
        </div>
        <div class="w-full bg-gray-100 rounded-full h-2">
          <div
            class="bg-blue-500 h-2 rounded-full transition-all duration-300"
            :style="{ width: `${(completedCount / totalCases) * 100}%` }"
          ></div>
        </div>
      </div>
    </div>

    <!-- Start button -->
    <div v-if="run && run.status === 'pending'" class="mb-6">
      <button @click="startStream" class="btn-primary" :disabled="streaming">Start Evaluation</button>
    </div>

    <!-- Live SSE log -->
    <div v-if="sseLog.length > 0" class="card mb-6">
      <div class="flex items-center justify-between mb-2">
        <h3 class="text-sm font-semibold text-gray-700">Live progress</h3>
        <span v-if="streaming" class="text-xs text-blue-500 animate-pulse">● streaming</span>
      </div>
      <div class="bg-gray-900 rounded-lg p-4 font-mono text-xs overflow-y-auto max-h-48" ref="logEl">
        <div v-for="(line, idx) in sseLog" :key="idx" :class="line.class" class="mb-0.5 leading-relaxed">
          {{ line.text }}
        </div>
      </div>
    </div>

    <!-- Per-case results -->
    <div v-if="results.length > 0">
      <h3 class="font-semibold text-gray-800 mb-4">Per-Case Results</h3>
      <div class="space-y-4">
        <div
          v-for="(r, idx) in results"
          :key="r.id"
          class="border rounded-xl overflow-hidden"
          :class="r.hallucination_flags && r.hallucination_flags.length > 0 ? 'border-amber-200' : 'border-gray-200'"
        >
          <!-- Result header row -->
          <div class="flex items-center gap-3 p-4 bg-white flex-wrap">
            <span class="text-sm text-gray-400 font-mono w-6">#{{ idx + 1 }}</span>

            <!-- Combined score -->
            <div class="flex flex-col items-center">
              <span :class="scoreBadge(r.llm_score)" class="px-2 py-0.5 rounded-full text-sm font-bold">
                {{ r.llm_score !== null ? r.llm_score.toFixed(1) : '—' }}
              </span>
              <span class="text-xs text-gray-400 mt-0.5">combined</span>
            </div>

            <!-- Content score (full_pipeline / content_builder only) -->
            <div v-if="r.content_score !== null && r.content_score !== undefined" class="flex flex-col items-center">
              <span :class="scoreBadge(r.content_score)" class="px-2 py-0.5 rounded-full text-sm font-bold opacity-80">
                {{ r.content_score.toFixed(1) }}
              </span>
              <span class="text-xs text-gray-400 mt-0.5">content</span>
            </div>

            <!-- Hallucination score -->
            <div v-if="r.hallucination_score !== null && r.hallucination_score !== undefined" class="flex flex-col items-center">
              <span :class="hallucinationBadge(r.hallucination_score)" class="px-2 py-0.5 rounded-full text-sm font-bold">
                {{ r.hallucination_score.toFixed(1) }}
              </span>
              <span class="text-xs text-gray-400 mt-0.5">grounding</span>
            </div>

            <!-- Flag count pill -->
            <span
              v-if="r.hallucination_flags && r.hallucination_flags.length > 0"
              class="flex items-center gap-1 px-2 py-0.5 rounded-full bg-amber-100 text-amber-700 text-xs font-semibold"
            >
              ⚠ {{ r.hallucination_flags.length }} unsupported claim{{ r.hallucination_flags.length !== 1 ? 's' : '' }}
            </span>
            <span
              v-else-if="r.hallucination_score !== null && r.hallucination_score !== undefined"
              class="flex items-center gap-1 px-2 py-0.5 rounded-full bg-green-100 text-green-700 text-xs font-semibold"
            >
              ✓ fully grounded
            </span>

            <span v-if="r.error" class="px-2 py-0.5 rounded-full text-xs bg-red-100 text-red-700">error</span>
            <span class="ml-auto text-xs text-gray-400">{{ r.latency_ms ? `${(r.latency_ms / 1000).toFixed(1)}s` : '' }}</span>
          </div>

          <!-- Reasoning summary -->
          <div v-if="r.llm_reasoning" class="px-4 pb-3 text-sm text-gray-600 bg-gray-50 border-t border-gray-100">
            {{ r.llm_reasoning }}
          </div>

          <!-- Error -->
          <div v-if="r.error" class="px-4 pb-3 text-xs text-red-600 bg-red-50 border-t border-red-100">
            {{ r.error }}
          </div>

          <!-- Expand controls -->
          <div class="flex gap-3 px-4 py-2 border-t border-gray-100 bg-white flex-wrap">
            <button
              v-if="r.research_findings_used || r.hallucination_flags?.length"
              @click="r._showResearch = !r._showResearch"
              :class="r._showResearch ? 'text-amber-700 font-semibold' : 'text-amber-600 hover:text-amber-800'"
              class="text-xs"
            >
              {{ r._showResearch ? '▼' : '▶' }} Research &amp; Hallucination Flags
            </button>
            <button
              v-if="r.actual_output"
              @click="r._showOutput = !r._showOutput"
              class="text-xs text-blue-500 hover:text-blue-700"
            >
              {{ r._showOutput ? '▼ Hide course' : '▶ Show generated course' }}
            </button>
          </div>

          <!-- Research + Flags panel -->
          <div v-if="r._showResearch" class="border-t border-amber-200 bg-amber-50">
            <!-- Unsupported claims list -->
            <div v-if="r.hallucination_flags && r.hallucination_flags.length > 0" class="p-4 border-b border-amber-200">
              <h4 class="text-xs font-semibold text-amber-800 uppercase tracking-wide mb-3">
                ⚠ Unsupported Claims ({{ r.hallucination_flags.length }})
              </h4>
              <p class="text-xs text-amber-700 mb-3 italic">
                The following statements appear in the generated course but cannot be verified from the research gathered below.
                Review the research to determine if the judge's assessment is correct.
              </p>
              <ol class="space-y-2">
                <li
                  v-for="(flag, fi) in r.hallucination_flags"
                  :key="fi"
                  class="flex gap-2 text-sm"
                >
                  <span class="flex-shrink-0 w-5 h-5 rounded-full bg-amber-200 text-amber-800 text-xs flex items-center justify-center font-bold">{{ fi + 1 }}</span>
                  <span class="text-amber-900">{{ flag }}</span>
                </li>
              </ol>
            </div>
            <div v-else-if="r.hallucination_score !== null" class="p-4 border-b border-green-200 bg-green-50">
              <p class="text-sm text-green-700 font-medium">✓ No unsupported claims detected — all facts appear traceable to the research.</p>
            </div>

            <!-- Research findings -->
            <div v-if="r.research_findings_used" class="p-4">
              <div class="flex items-center justify-between mb-2">
                <h4 class="text-xs font-semibold text-gray-600 uppercase tracking-wide">Raw Wikipedia Source Material</h4>
                <span class="text-xs text-gray-400">{{ r.research_findings_used.length.toLocaleString() }} chars</span>
              </div>
              <div class="bg-white border border-gray-200 rounded-lg p-3 text-xs text-gray-700 max-h-72 overflow-y-auto whitespace-pre-wrap leading-relaxed font-mono">
                {{ r.research_findings_used }}
              </div>
            </div>
            <div v-else class="p-4 text-xs text-gray-400 italic">
              Raw Wikipedia source material not stored for this result (available for full_pipeline runs).
            </div>
          </div>

          <!-- Generated course output -->
          <div v-if="r._showOutput && r.actual_output" class="border-t border-gray-200 p-4 bg-gray-50">
            <h4 class="text-xs font-semibold text-gray-600 uppercase tracking-wide mb-2">Generated Course</h4>
            <div class="bg-white border border-gray-200 rounded-lg p-3 text-xs text-gray-700 max-h-72 overflow-y-auto whitespace-pre-wrap leading-relaxed">
              {{ r.actual_output }}
            </div>
          </div>
        </div>
      </div>
    </div>

    <!-- Empty state -->
    <div v-else-if="run && run.status === 'pending'" class="text-center py-12 text-gray-400">
      Click "Start Evaluation" to begin.
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, nextTick } from 'vue'
import { useRoute } from 'vue-router'
import { useAuthStore } from '../stores/auth.js'

const route = useRoute()
const authStore = useAuthStore()
const runId = route.params.id

const run = ref(null)
const results = ref([])
const sseLog = ref([])
const streaming = ref(false)
const totalCases = ref(0)
const completedCount = ref(0)
const logEl = ref(null)

function authHeaders() {
  return { Authorization: `Bearer ${authStore.token}` }
}

// ── Computed hallucination summary ─────────────────────────────────────────────

const hasHallucinationData = computed(() =>
  results.value.some((r) => r.hallucination_score !== null && r.hallucination_score !== undefined)
)

const avgContentScore = computed(() => {
  const scored = results.value.filter((r) => r.content_score !== null && r.content_score !== undefined)
  if (!scored.length) return 0
  return scored.reduce((s, r) => s + r.content_score, 0) / scored.length
})

const avgHallucinationScore = computed(() => {
  const scored = results.value.filter((r) => r.hallucination_score !== null && r.hallucination_score !== undefined)
  if (!scored.length) return 0
  return scored.reduce((s, r) => s + r.hallucination_score, 0) / scored.length
})

const totalFlagCount = computed(() =>
  results.value.reduce((n, r) => n + (r.hallucination_flags?.length || 0), 0)
)

// ── Data loading ───────────────────────────────────────────────────────────────

async function loadRun() {
  const res = await fetch(`/api/v1/eval/runs/${runId}`, { headers: authHeaders() })
  if (res.ok) run.value = await res.json()
}

async function loadResults() {
  const res = await fetch(`/api/v1/eval/runs/${runId}/results`, { headers: authHeaders() })
  if (res.ok) {
    const data = await res.json()
    results.value = data.map((r) => ({ ...r, _showResearch: false, _showOutput: false }))
  }
}

// ── SSE execution ──────────────────────────────────────────────────────────────

async function startStream() {
  if (streaming.value) return
  streaming.value = true
  sseLog.value = []

  const res = await fetch(`/api/v1/eval/runs/${runId}/stream`, { headers: authHeaders() })
  if (!res.ok) {
    const body = await res.json().catch(() => ({}))
    sseLog.value.push({ text: `Error: ${body.detail || res.statusText}`, class: 'text-red-400' })
    streaming.value = false
    await loadRun()
    return
  }

  const reader = res.body.getReader()
  const decoder = new TextDecoder()
  let buffer = ''

  while (true) {
    const { done, value } = await reader.read()
    if (done) break
    buffer += decoder.decode(value, { stream: true })
    const parts = buffer.split('\n\n')
    buffer = parts.pop()
    for (const part of parts) {
      const line = part.trim()
      if (!line.startsWith('data: ')) continue
      let event
      try { event = JSON.parse(line.slice(6)) } catch { continue }
      handleEvent(event)
    }
    await nextTick()
    if (logEl.value) logEl.value.scrollTop = logEl.value.scrollHeight
  }

  streaming.value = false
  await loadRun()
  await loadResults()
}

function handleEvent(event) {
  switch (event.type) {
    case 'start':
      totalCases.value = event.total_cases
      completedCount.value = 0
      sseLog.value.push({ text: `Starting: ${event.total_cases} case(s) × ${event.runs_per_case} run(s)`, class: 'text-blue-400' })
      break

    case 'case_start':
      sseLog.value.push({
        text: `[${event.index}/${event.total}] Running: ${event.topic || event.case_id.slice(0, 8)}`,
        class: 'text-yellow-300',
      })
      break

    case 'case_done': {
      completedCount.value++
      const combinedStr = event.score !== undefined ? `${Number(event.score).toFixed(1)}` : '?'
      const hallStr = event.hallucination_score !== undefined && event.hallucination_score !== null
        ? ` | grounding ${Number(event.hallucination_score).toFixed(1)}`
        : ''
      const flagStr = event.hallucination_flag_count > 0 ? ` ⚠ ${event.hallucination_flag_count} flag(s)` : ''
      const cls = event.error ? 'text-red-400' : Number(event.score) >= 7 ? 'text-green-400' : Number(event.score) >= 5 ? 'text-yellow-400' : 'text-orange-400'
      sseLog.value.push({
        text: `  ✓ ${combinedStr}/10${hallStr}${flagStr}${event.error ? ` — ${event.error}` : ''}`,
        class: cls,
      })
      break
    }

    case 'complete':
      sseLog.value.push({
        text: `Complete — avg ${Number(event.avg_score).toFixed(1)}/10 — ${event.passed ? 'PASS ✓' : 'FAIL ✗'} (threshold ${event.threshold})`,
        class: event.passed ? 'text-green-300 font-semibold' : 'text-red-400 font-semibold',
      })
      break

    case 'error':
    case 'case_error':
      sseLog.value.push({ text: `  ✗ Error: ${event.message}`, class: 'text-red-400' })
      break
  }
}

// ── Style helpers ──────────────────────────────────────────────────────────────

function statusBadge(s) {
  return {
    pending: 'bg-gray-100 text-gray-600',
    running: 'bg-blue-100 text-blue-700',
    completed: 'bg-green-100 text-green-700',
    failed: 'bg-red-100 text-red-700',
  }[s] || 'bg-gray-100 text-gray-600'
}

function scoreColor(score) {
  if (score >= 8) return 'text-green-600'
  if (score >= 6) return 'text-yellow-600'
  return 'text-red-600'
}

function scoreBadge(score) {
  if (score >= 8) return 'bg-green-100 text-green-700'
  if (score >= 6) return 'bg-yellow-100 text-yellow-700'
  if (score >= 4) return 'bg-orange-100 text-orange-700'
  return 'bg-red-100 text-red-700'
}

function hallucinationBadge(score) {
  // Inverted: low hallucination score = bad (red)
  if (score >= 8) return 'bg-green-100 text-green-700'
  if (score >= 6) return 'bg-yellow-100 text-yellow-700'
  if (score >= 4) return 'bg-orange-100 text-orange-700'
  return 'bg-red-100 text-red-700'
}

onMounted(async () => {
  await loadRun()
  await loadResults()
})
</script>
