<template>
  <div class="max-w-4xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
    <h1 class="text-2xl font-bold text-gray-900 mb-2">Cost Breakdown</h1>
    <p class="text-gray-500 mb-8">Pricing for running the Course Creator on Fly.io with OpenAI GPT-4o</p>

    <!-- Fly.io infrastructure costs -->
    <div class="card mb-6">
      <h2 class="text-lg font-semibold text-gray-900 mb-4">Fly.io Infrastructure</h2>
      <div class="overflow-x-auto">
        <table class="w-full text-sm">
          <thead>
            <tr class="border-b border-gray-200">
              <th class="text-left py-2 px-3 font-medium text-gray-600">Machine Type</th>
              <th class="text-left py-2 px-3 font-medium text-gray-600">vCPU</th>
              <th class="text-left py-2 px-3 font-medium text-gray-600">RAM</th>
              <th class="text-left py-2 px-3 font-medium text-gray-600">$/month (24/7)</th>
              <th class="text-left py-2 px-3 font-medium text-gray-600">Use Case</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="row in machineRows" :key="row.type" class="border-b border-gray-100">
              <td class="py-2 px-3 font-mono text-xs">{{ row.type }}</td>
              <td class="py-2 px-3">{{ row.cpu }}</td>
              <td class="py-2 px-3">{{ row.ram }}</td>
              <td class="py-2 px-3 font-medium">{{ row.price }}</td>
              <td class="py-2 px-3 text-gray-500">{{ row.use }}</td>
            </tr>
          </tbody>
        </table>
      </div>
      <p class="text-xs text-gray-400 mt-3">* Fly.io charges per second; auto-stop when idle reduces cost significantly. Free tier includes 3 shared-cpu-1x VMs.</p>
    </div>

    <!-- Scenario A: Single machine -->
    <div class="card mb-6 border-green-200 bg-green-50">
      <div class="flex items-start justify-between">
        <div>
          <h2 class="text-lg font-semibold text-green-900 mb-1">Option A: Single Machine (Low Cost)</h2>
          <p class="text-sm text-green-700">One shared-cpu-1x machine running backend + static frontend via Honcho</p>
        </div>
        <span class="text-2xl font-bold text-green-700">~$3–5/mo</span>
      </div>
      <table class="w-full text-sm mt-4">
        <thead>
          <tr class="border-b border-green-200">
            <th class="text-left py-2 font-medium text-green-800">Component</th>
            <th class="text-left py-2 font-medium text-green-800">Config</th>
            <th class="text-right py-2 font-medium text-green-800">Cost/mo</th>
          </tr>
        </thead>
        <tbody>
          <tr class="border-b border-green-100">
            <td class="py-2">Backend + Frontend (combined)</td>
            <td class="py-2 text-green-700">shared-cpu-1x, 256MB RAM</td>
            <td class="py-2 text-right font-medium">$3.19</td>
          </tr>
          <tr class="border-b border-green-100">
            <td class="py-2">Persistent Volume (SQLite)</td>
            <td class="py-2 text-green-700">1 GB</td>
            <td class="py-2 text-right font-medium">$0.15</td>
          </tr>
          <tr class="border-b border-green-100">
            <td class="py-2">Outbound bandwidth</td>
            <td class="py-2 text-green-700">&lt;10 GB (first 100 GB free)</td>
            <td class="py-2 text-right font-medium">$0.00</td>
          </tr>
          <tr class="font-bold text-green-900">
            <td class="py-2" colspan="2">Total Infrastructure</td>
            <td class="py-2 text-right">~$3.34/mo</td>
          </tr>
        </tbody>
      </table>
    </div>

    <!-- Scenario B: Scalable -->
    <div class="card mb-6 border-blue-200 bg-blue-50">
      <div class="flex items-start justify-between">
        <div>
          <h2 class="text-lg font-semibold text-blue-900 mb-1">Option B: Scalable (2 Apps)</h2>
          <p class="text-sm text-blue-700">Separate backend (shared-cpu-2x) + frontend (nginx), auto-scales</p>
        </div>
        <span class="text-2xl font-bold text-blue-700">~$12–25/mo</span>
      </div>
      <table class="w-full text-sm mt-4">
        <thead>
          <tr class="border-b border-blue-200">
            <th class="text-left py-2 font-medium text-blue-800">Component</th>
            <th class="text-left py-2 font-medium text-blue-800">Config</th>
            <th class="text-right py-2 font-medium text-blue-800">Cost/mo</th>
          </tr>
        </thead>
        <tbody>
          <tr class="border-b border-blue-100">
            <td class="py-2">Backend (min 1 machine)</td>
            <td class="py-2 text-blue-700">shared-cpu-2x, 1GB RAM</td>
            <td class="py-2 text-right font-medium">$6.10</td>
          </tr>
          <tr class="border-b border-blue-100">
            <td class="py-2">Frontend (min 1 machine)</td>
            <td class="py-2 text-blue-700">shared-cpu-1x, 256MB RAM</td>
            <td class="py-2 text-right font-medium">$3.19</td>
          </tr>
          <tr class="border-b border-blue-100">
            <td class="py-2">Persistent Volume</td>
            <td class="py-2 text-blue-700">3 GB SSD</td>
            <td class="py-2 text-right font-medium">$0.45</td>
          </tr>
          <tr class="font-bold text-blue-900">
            <td class="py-2" colspan="2">Base Infrastructure</td>
            <td class="py-2 text-right">~$9.74/mo</td>
          </tr>
        </tbody>
      </table>
    </div>

    <!-- LLM Costs -->
    <div class="card mb-6">
      <h2 class="text-lg font-semibold text-gray-900 mb-4">OpenAI API Costs per Course Generation</h2>
      <div class="overflow-x-auto">
        <table class="w-full text-sm">
          <thead>
            <tr class="border-b border-gray-200">
              <th class="text-left py-2 px-3 font-medium text-gray-600">Model</th>
              <th class="text-left py-2 px-3 font-medium text-gray-600">Input ($/M tokens)</th>
              <th class="text-left py-2 px-3 font-medium text-gray-600">Output ($/M tokens)</th>
              <th class="text-left py-2 px-3 font-medium text-gray-600">Avg Cost/Course</th>
              <th class="text-left py-2 px-3 font-medium text-gray-600">Quality</th>
            </tr>
          </thead>
          <tbody>
            <tr class="border-b border-gray-100 bg-blue-50">
              <td class="py-2 px-3 font-medium">gpt-4o (used)</td>
              <td class="py-2 px-3">$2.50</td>
              <td class="py-2 px-3">$10.00</td>
              <td class="py-2 px-3 font-medium text-blue-700">~$0.10–0.18</td>
              <td class="py-2 px-3">Excellent</td>
            </tr>
            <tr class="border-b border-gray-100">
              <td class="py-2 px-3 font-medium">gpt-4o-mini</td>
              <td class="py-2 px-3">$0.15</td>
              <td class="py-2 px-3">$0.60</td>
              <td class="py-2 px-3 font-medium text-green-700">~$0.01–0.02</td>
              <td class="py-2 px-3">Good</td>
            </tr>
            <tr>
              <td class="py-2 px-3 font-medium">gpt-4.1</td>
              <td class="py-2 px-3">$2.00</td>
              <td class="py-2 px-3">$8.00</td>
              <td class="py-2 px-3 font-medium text-purple-600">~$0.08–0.15</td>
              <td class="py-2 px-3">Excellent</td>
            </tr>
          </tbody>
        </table>
      </div>
      <p class="text-xs text-gray-400 mt-3">* Estimates based on ~20k input tokens + ~5k output tokens per generation with 1-2 research iterations. Actual usage varies.</p>
    </div>

    <!-- Monthly estimate calculator -->
    <div class="card">
      <h2 class="text-lg font-semibold text-gray-900 mb-4">Monthly Cost Estimator</h2>
      <div class="flex items-center space-x-4 mb-4">
        <label class="text-sm font-medium text-gray-700">Courses per month:</label>
        <input
          v-model.number="monthlyVolume"
          type="range"
          min="1"
          max="500"
          step="1"
          class="w-48"
        />
        <span class="text-sm font-bold text-gray-900 w-12">{{ monthlyVolume }}</span>
      </div>
      <div class="grid grid-cols-2 gap-4">
        <div class="bg-green-50 rounded-lg p-4">
          <div class="text-sm font-medium text-green-800 mb-2">Single Machine (Option A)</div>
          <div class="text-2xl font-bold text-green-700">${{ singleMachineCost }}</div>
          <div class="text-xs text-green-600 mt-1">$3.34 infra + {{ monthlyVolume }} × $0.10 LLM</div>
        </div>
        <div class="bg-blue-50 rounded-lg p-4">
          <div class="text-sm font-medium text-blue-800 mb-2">Scalable (Option B)</div>
          <div class="text-2xl font-bold text-blue-700">${{ scalableCost }}</div>
          <div class="text-xs text-blue-600 mt-1">$9.74 infra + {{ monthlyVolume }} × $0.10 LLM</div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed } from 'vue'

const monthlyVolume = ref(10)

const singleMachineCost = computed(() =>
  (3.34 + monthlyVolume.value * 0.1).toFixed(2)
)

const scalableCost = computed(() =>
  (9.74 + monthlyVolume.value * 0.1).toFixed(2)
)

const machineRows = [
  { type: 'shared-cpu-1x', cpu: '1 shared', ram: '256 MB', price: '$3.19', use: 'Frontend / single-machine mode' },
  { type: 'shared-cpu-2x', cpu: '2 shared', ram: '512 MB', price: '$6.10', use: 'Backend API' },
  { type: 'shared-cpu-4x', cpu: '4 shared', ram: '1 GB', price: '$12.20', use: 'High-traffic backend' },
  { type: 'performance-1x', cpu: '1 dedicated', ram: '2 GB', price: '$29.00', use: 'Production workloads' },
]
</script>
