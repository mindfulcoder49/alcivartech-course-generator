<template>
  <div class="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
    <!-- Header -->
    <div class="flex items-center justify-between mb-6">
      <div>
        <h1 class="text-2xl font-bold text-gray-900">Evaluation Dashboard</h1>
        <p class="text-sm text-gray-500 mt-1">Create test sets, generate golden answers, and run agent evaluations.</p>
      </div>
      <button @click="showCreateModal = true" class="btn-primary">+ New Test Set</button>
    </div>

    <!-- Deploy gate banner -->
    <div v-if="gateTestSet" class="bg-green-50 border border-green-200 rounded-lg p-3 mb-4 flex items-center justify-between">
      <div class="flex items-center gap-2 text-sm text-green-800">
        <span class="text-lg">🚦</span>
        <span><strong>Deploy gate:</strong> {{ gateTestSet.name }}</span>
        <span class="text-xs text-green-600">({{ gateTestSet.agent_type.replace('_', ' ') }} · {{ gateTestSet.case_count }} cases)</span>
      </div>
      <button @click="setGate(gateTestSet.id)" class="text-xs text-green-700 hover:text-red-600 underline">Clear gate</button>
    </div>
    <div v-else class="bg-amber-50 border border-amber-200 rounded-lg p-3 mb-4 text-sm text-amber-800">
      No deploy gate set. Click <strong>Set as Gate</strong> on a test set below to activate the CI/CD gate.
    </div>

    <!-- Error banner -->
    <div v-if="error" class="bg-red-50 border border-red-200 rounded-lg p-3 mb-4 text-sm text-red-700">
      {{ error }}
    </div>

    <!-- Test sets list -->
    <div v-if="testSets.length === 0 && !loading" class="card text-center py-12 text-gray-400">
      No test sets yet. Create one to get started.
    </div>

    <div v-else class="space-y-4">
      <div
        v-for="ts in testSets"
        :key="ts.id"
        class="card"
      >
        <div class="flex items-start justify-between">
          <div class="flex-1 min-w-0">
            <div class="flex items-center gap-3 flex-wrap">
              <h2 class="font-semibold text-gray-900 truncate">{{ ts.name }}</h2>
              <span :class="agentTypeBadge(ts.agent_type)" class="px-2 py-0.5 rounded-full text-xs font-medium">
                {{ ts.agent_type.replace('_', ' ') }}
              </span>
              <span class="text-xs text-gray-400">{{ ts.case_count }} case{{ ts.case_count !== 1 ? 's' : '' }}</span>
              <span v-if="ts.is_gate" class="flex items-center gap-1 px-2 py-0.5 rounded-full bg-green-100 text-green-700 text-xs font-semibold">
                🚦 Deploy Gate
              </span>
            </div>
            <p v-if="ts.description" class="text-sm text-gray-500 mt-1 truncate">{{ ts.description }}</p>
            <p class="text-xs text-gray-400 mt-1">Created {{ formatDate(ts.created_at) }}</p>
          </div>

          <!-- Actions -->
          <div class="flex items-center gap-2 ml-4 flex-shrink-0 flex-wrap justify-end">
            <button @click="openGenerateCases(ts)" class="text-xs px-3 py-1.5 rounded-md bg-blue-50 text-blue-700 hover:bg-blue-100">
              Generate Cases
            </button>
            <button @click="generateGolden(ts.id)" class="text-xs px-3 py-1.5 rounded-md bg-amber-50 text-amber-700 hover:bg-amber-100">
              Golden Answers
            </button>
            <button @click="openRunModal(ts)" class="text-xs px-3 py-1.5 rounded-md bg-green-50 text-green-700 hover:bg-green-100">
              Run Eval
            </button>
            <button @click="openTestSet(ts.id)" class="text-xs px-3 py-1.5 rounded-md bg-gray-100 text-gray-600 hover:bg-gray-200">
              View Cases
            </button>
            <button
              @click="setGate(ts.id)"
              :class="ts.is_gate ? 'bg-green-100 text-green-700 hover:bg-red-50 hover:text-red-600' : 'bg-gray-100 text-gray-600 hover:bg-green-50 hover:text-green-700'"
              class="text-xs px-3 py-1.5 rounded-md transition-colors"
            >
              {{ ts.is_gate ? '🚦 Unset Gate' : 'Set as Gate' }}
            </button>
            <a :href="`/api/v1/eval/export/${ts.id}`" :download="`testset-${ts.id.slice(0,8)}.json`"
               class="text-xs px-3 py-1.5 rounded-md bg-gray-100 text-gray-600 hover:bg-gray-200">
              Export
            </a>
            <button @click="deleteTestSet(ts.id, ts.name)" class="text-xs text-red-400 hover:text-red-600 px-2">
              ✕
            </button>
          </div>
        </div>
      </div>
    </div>

    <!-- Recent runs -->
    <div class="mt-10">
      <div class="flex items-center justify-between mb-3">
        <h2 class="font-semibold text-gray-800">Recent Eval Runs</h2>
        <button @click="loadRuns" class="text-sm text-blue-600 hover:underline">Refresh</button>
      </div>
      <div v-if="runs.length === 0" class="text-sm text-gray-400">No eval runs yet.</div>
      <div class="space-y-2">
        <div
          v-for="run in runs"
          :key="run.id"
          class="flex items-center justify-between p-3 bg-gray-50 rounded-lg hover:bg-gray-100 cursor-pointer"
          @click="$router.push(`/admin/eval/runs/${run.id}`)"
        >
          <div class="flex items-center gap-3">
            <span :class="runStatusBadge(run.status)" class="px-2 py-0.5 rounded-full text-xs font-medium">
              {{ run.status }}
            </span>
            <span class="text-sm text-gray-700">{{ run.id.slice(0, 8) }}…</span>
            <span class="text-xs text-gray-400">threshold {{ run.threshold_score }}</span>
          </div>
          <div class="flex items-center gap-4">
            <span v-if="run.actual_avg_score !== null" :class="scoreColor(run.actual_avg_score)" class="text-sm font-semibold">
              {{ run.actual_avg_score.toFixed(1) }}/10
            </span>
            <span v-if="run.passed_threshold !== null"
              :class="run.passed_threshold ? 'text-green-600' : 'text-red-600'"
              class="text-xs font-semibold">
              {{ run.passed_threshold ? 'PASS' : 'FAIL' }}
            </span>
            <span class="text-xs text-gray-400">{{ formatDate(run.created_at) }}</span>
          </div>
        </div>
      </div>
    </div>

    <!-- SSE log panel (generate cases / golden answers progress) -->
    <div v-if="sseLog.length > 0" class="mt-8 card">
      <div class="flex items-center justify-between mb-3">
        <h3 class="font-semibold text-gray-800">{{ sseTitle }}</h3>
        <button @click="sseLog = []" class="text-xs text-gray-400 hover:text-gray-600">Clear</button>
      </div>
      <div class="bg-gray-900 rounded-lg p-4 font-mono text-xs overflow-y-auto max-h-64">
        <div v-for="(line, idx) in sseLog" :key="idx" :class="line.class" class="mb-1">
          {{ line.text }}
        </div>
      </div>
    </div>

    <!-- View cases modal -->
    <div v-if="openedTestSet" class="fixed inset-0 bg-black/40 flex items-center justify-center z-50 p-4">
      <div class="bg-white rounded-xl shadow-xl w-full max-w-3xl max-h-[80vh] flex flex-col">
        <div class="flex items-center justify-between px-6 py-4 border-b">
          <h3 class="font-semibold text-gray-900">Test Cases — {{ openedTestSet.name }}</h3>
          <button @click="openedTestSet = null" class="text-gray-400 hover:text-gray-600 text-xl">×</button>
        </div>
        <div class="overflow-y-auto flex-1 p-6 space-y-4">
          <div v-if="openedCases.length === 0" class="text-gray-400 text-sm">No cases yet.</div>
          <div v-for="(c, idx) in openedCases" :key="c.id" class="border rounded-lg p-4">
            <div class="flex items-start justify-between gap-2">
              <div class="flex-1 min-w-0">
                <div class="text-xs text-gray-400 mb-1">#{{ idx + 1 }} — {{ c.id.slice(0, 8) }}</div>
                <div class="text-sm font-medium text-gray-800 mb-1">
                  Topic: {{ parseInput(c.input_json).topic }}
                </div>
                <div v-if="c.notes" class="text-xs text-gray-500 italic mb-2">{{ c.notes }}</div>
                <div v-if="c.golden_output" class="text-xs text-gray-600 bg-gray-50 rounded p-2 max-h-20 overflow-y-auto">
                  <span class="font-semibold">Golden:</span> {{ c.golden_output.slice(0, 200) }}{{ c.golden_output.length > 200 ? '…' : '' }}
                </div>
                <div v-else class="text-xs text-amber-500">No golden answer yet.</div>
              </div>
              <button @click="deleteCase(c.id)" class="text-xs text-red-400 hover:text-red-600 flex-shrink-0">✕</button>
            </div>
          </div>
        </div>
        <div class="px-6 py-4 border-t flex justify-end">
          <button @click="openedTestSet = null" class="btn-secondary text-sm">Close</button>
        </div>
      </div>
    </div>

    <!-- Create test set modal -->
    <div v-if="showCreateModal" class="fixed inset-0 bg-black/40 flex items-center justify-center z-50 p-4">
      <div class="bg-white rounded-xl shadow-xl w-full max-w-md p-6">
        <h3 class="font-semibold text-gray-900 mb-4">Create Test Set</h3>
        <div class="space-y-3">
          <div>
            <label class="block text-sm font-medium text-gray-700 mb-1">Name</label>
            <input v-model="newTs.name" class="input-field" placeholder="e.g. Researcher regression v1" />
          </div>
          <div>
            <label class="block text-sm font-medium text-gray-700 mb-1">Description</label>
            <input v-model="newTs.description" class="input-field" placeholder="Optional description" />
          </div>
          <div>
            <label class="block text-sm font-medium text-gray-700 mb-1">Agent type</label>
            <select v-model="newTs.agent_type" class="input-field">
              <option value="researcher">Researcher</option>
              <option value="judge">Judge</option>
              <option value="content_builder">Content Builder</option>
              <option value="full_pipeline">Full Pipeline</option>
            </select>
          </div>
        </div>
        <div class="flex gap-3 mt-5">
          <button @click="createTestSet" class="btn-primary flex-1" :disabled="!newTs.name">Create</button>
          <button @click="showCreateModal = false" class="btn-secondary flex-1">Cancel</button>
        </div>
      </div>
    </div>

    <!-- Generate cases modal -->
    <div v-if="generateCasesTarget" class="fixed inset-0 bg-black/40 flex items-center justify-center z-50 p-4">
      <div class="bg-white rounded-xl shadow-xl w-full max-w-sm p-6">
        <h3 class="font-semibold text-gray-900 mb-1">Generate Test Cases</h3>
        <p class="text-sm text-gray-500 mb-4">{{ generateCasesTarget.name }}</p>
        <div>
          <label class="block text-sm font-medium text-gray-700 mb-1">Number of cases (1–20)</label>
          <input v-model.number="generateN" type="number" min="1" max="20" class="input-field" />
        </div>
        <div class="flex gap-3 mt-5">
          <button @click="runGenerateCases" class="btn-primary flex-1" :disabled="generating">
            {{ generating ? 'Generating…' : 'Generate' }}
          </button>
          <button @click="generateCasesTarget = null" class="btn-secondary flex-1">Cancel</button>
        </div>
      </div>
    </div>

    <!-- Run eval modal -->
    <div v-if="runModalTarget" class="fixed inset-0 bg-black/40 flex items-center justify-center z-50 p-4">
      <div class="bg-white rounded-xl shadow-xl w-full max-w-sm p-6">
        <h3 class="font-semibold text-gray-900 mb-1">Run Evaluation</h3>
        <p class="text-sm text-gray-500 mb-4">{{ runModalTarget.name }}</p>
        <div class="space-y-3">
          <div>
            <label class="block text-sm font-medium text-gray-700 mb-1">
              Pass threshold (0–10, default 7.0)
            </label>
            <input v-model.number="runOptions.threshold" type="number" min="0" max="10" step="0.5" class="input-field" />
          </div>
          <div>
            <label class="block text-sm font-medium text-gray-700 mb-1">
              Runs per case (1–5)
            </label>
            <input v-model.number="runOptions.runs_per_case" type="number" min="1" max="5" class="input-field" />
          </div>
        </div>
        <div class="flex gap-3 mt-5">
          <button @click="startEvalRun" class="btn-primary flex-1">Start Run</button>
          <button @click="runModalTarget = null" class="btn-secondary flex-1">Cancel</button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '../stores/auth.js'

const router = useRouter()
const authStore = useAuthStore()

const testSets = ref([])
const runs = ref([])
const loading = ref(false)
const error = ref('')
const sseLog = ref([])
const sseTitle = ref('')
const generating = ref(false)

// Modals
const showCreateModal = ref(false)
const newTs = ref({ name: '', description: '', agent_type: 'researcher' })
const generateCasesTarget = ref(null)
const generateN = ref(5)
const runModalTarget = ref(null)
const runOptions = ref({ threshold: 7.0, runs_per_case: 1 })
const openedTestSet = ref(null)
const openedCases = ref([])

function authHeaders() {
  return { Authorization: `Bearer ${authStore.token}`, 'Content-Type': 'application/json' }
}

const gateTestSet = computed(() => testSets.value.find((ts) => ts.is_gate) || null)

async function loadTestSets() {
  loading.value = true
  const res = await fetch('/api/v1/eval/test-sets', { headers: authHeaders() })
  if (res.ok) testSets.value = await res.json()
  loading.value = false
}

async function setGate(tsId) {
  const res = await fetch(`/api/v1/eval/test-sets/${tsId}/set-gate`, {
    method: 'PATCH',
    headers: authHeaders(),
  })
  if (res.ok) {
    const updated = await res.json()
    // Update is_gate on all rows locally
    testSets.value = testSets.value.map((ts) => ({
      ...ts,
      is_gate: ts.id === tsId ? updated.is_gate : false,
    }))
  } else {
    error.value = 'Failed to update gate setting.'
  }
}

async function loadRuns() {
  const res = await fetch('/api/v1/eval/runs', { headers: authHeaders() })
  if (res.ok) runs.value = await res.json()
}

async function createTestSet() {
  const res = await fetch('/api/v1/eval/test-sets', {
    method: 'POST',
    headers: authHeaders(),
    body: JSON.stringify(newTs.value),
  })
  if (res.ok) {
    showCreateModal.value = false
    newTs.value = { name: '', description: '', agent_type: 'researcher' }
    await loadTestSets()
  } else {
    error.value = 'Failed to create test set.'
  }
}

async function deleteTestSet(id, name) {
  if (!confirm(`Delete test set "${name}" and all its cases?`)) return
  const res = await fetch(`/api/v1/eval/test-sets/${id}`, { method: 'DELETE', headers: authHeaders() })
  if (res.ok) await loadTestSets()
}

async function openTestSet(id) {
  const res = await fetch(`/api/v1/eval/test-sets/${id}`, { headers: authHeaders() })
  if (res.ok) {
    const data = await res.json()
    openedTestSet.value = data
    openedCases.value = data.cases || []
  }
}

async function deleteCase(caseId) {
  if (!confirm('Delete this test case?')) return
  const res = await fetch(`/api/v1/eval/test-cases/${caseId}`, { method: 'DELETE', headers: authHeaders() })
  if (res.ok) {
    openedCases.value = openedCases.value.filter((c) => c.id !== caseId)
    await loadTestSets()
  }
}

function openGenerateCases(ts) {
  generateCasesTarget.value = ts
  generateN.value = 5
}

async function runGenerateCases() {
  generating.value = true
  sseLog.value = []
  sseTitle.value = `Generating cases for "${generateCasesTarget.value.name}"…`
  const tsId = generateCasesTarget.value.id
  generateCasesTarget.value = null

  const res = await fetch(`/api/v1/eval/test-sets/${tsId}/generate-cases`, {
    method: 'POST',
    headers: authHeaders(),
    body: JSON.stringify({ n: generateN.value }),
  })

  if (!res.ok) {
    sseLog.value.push({ text: 'Request failed.', class: 'text-red-400' })
    generating.value = false
    return
  }

  await consumeSSE(res, (event) => {
    if (event.type === 'case_created') {
      sseLog.value.push({
        text: `[${event.index}/${event.total}] Created: ${event.topic}`,
        class: 'text-green-400',
      })
    } else if (event.type === 'complete') {
      sseLog.value.push({ text: `Done. ${event.message}`, class: 'text-blue-400' })
    } else if (event.type === 'error') {
      sseLog.value.push({ text: `Error: ${event.message}`, class: 'text-red-400' })
    }
  })

  generating.value = false
  await loadTestSets()
}

async function generateGolden(tsId) {
  sseLog.value = []
  sseTitle.value = 'Generating golden answers…'

  const res = await fetch(`/api/v1/eval/test-sets/${tsId}/generate-golden`, {
    method: 'POST',
    headers: authHeaders(),
  })

  if (!res.ok) {
    sseLog.value.push({ text: 'Request failed.', class: 'text-red-400' })
    return
  }

  await consumeSSE(res, (event) => {
    if (event.type === 'case_start') {
      sseLog.value.push({
        text: `[${event.index}/${event.total}] Running: ${event.topic}`,
        class: 'text-yellow-400',
      })
    } else if (event.type === 'case_done') {
      sseLog.value.push({
        text: `  ✓ Done: ${event.preview}`,
        class: 'text-green-400',
      })
    } else if (event.type === 'case_error') {
      sseLog.value.push({ text: `  ✗ Error: ${event.message}`, class: 'text-red-400' })
    } else if (event.type === 'complete') {
      sseLog.value.push({ text: `Done.`, class: 'text-blue-400' })
    }
  })
}

function openRunModal(ts) {
  runModalTarget.value = ts
  runOptions.value = { threshold: 7.0, runs_per_case: 1 }
}

async function startEvalRun() {
  const tsId = runModalTarget.value.id
  runModalTarget.value = null

  const res = await fetch('/api/v1/eval/runs', {
    method: 'POST',
    headers: authHeaders(),
    body: JSON.stringify({
      test_set_id: tsId,
      threshold_score: runOptions.value.threshold,
      runs_per_case: runOptions.value.runs_per_case,
    }),
  })

  if (!res.ok) {
    error.value = 'Failed to create eval run.'
    return
  }

  const run = await res.json()
  router.push(`/admin/eval/runs/${run.id}`)
}

// ── Helpers ────────────────────────────────────────────────────────────────────

async function consumeSSE(response, onEvent) {
  const reader = response.body.getReader()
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
      if (line.startsWith('data: ')) {
        try {
          onEvent(JSON.parse(line.slice(6)))
        } catch {}
      }
    }
  }
}

function parseInput(inputJson) {
  try { return JSON.parse(inputJson) } catch { return {} }
}

function agentTypeBadge(type) {
  const map = {
    researcher: 'bg-blue-100 text-blue-700',
    judge: 'bg-amber-100 text-amber-700',
    content_builder: 'bg-purple-100 text-purple-700',
    full_pipeline: 'bg-green-100 text-green-700',
  }
  return map[type] || 'bg-gray-100 text-gray-600'
}

function runStatusBadge(s) {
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

function formatDate(dt) {
  return new Date(dt).toLocaleDateString()
}

onMounted(() => {
  loadTestSets()
  loadRuns()
})
</script>
