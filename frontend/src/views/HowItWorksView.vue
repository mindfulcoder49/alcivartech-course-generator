<template>
  <div class="max-w-4xl mx-auto px-4 sm:px-6 lg:px-8 py-10">
    <div class="text-center mb-10">
      <h1 class="text-3xl font-bold text-gray-900">How This Works</h1>
      <p class="mt-3 text-lg text-gray-500 max-w-2xl mx-auto">
        A multi-agent AI pipeline that researches, evaluates, and builds a complete course — fully automated with real-time streaming.
      </p>
    </div>

    <!-- Pipeline diagram -->
    <div class="card mb-8">
      <h2 class="text-lg font-semibold text-gray-900 mb-6">The Generation Pipeline</h2>
      <div class="flex flex-col sm:flex-row items-center justify-between gap-2 text-sm">
        <div class="flex flex-col items-center text-center w-full sm:w-auto">
          <div class="w-16 h-16 bg-purple-100 rounded-full flex items-center justify-center text-2xl mb-2">🔍</div>
          <div class="font-semibold text-gray-800">Researcher</div>
          <div class="text-xs text-gray-500 mt-1 max-w-[120px]">Searches Wikipedia to build research findings</div>
        </div>

        <div class="flex items-center text-gray-300 text-xl rotate-90 sm:rotate-0">→</div>

        <div class="flex flex-col items-center text-center w-full sm:w-auto">
          <div class="w-16 h-16 bg-amber-100 rounded-full flex items-center justify-center text-2xl mb-2">⚖️</div>
          <div class="font-semibold text-gray-800">Judge</div>
          <div class="text-xs text-gray-500 mt-1 max-w-[120px]">Evaluates quality and decides pass or fail</div>
        </div>

        <div class="flex flex-col items-center">
          <div class="text-gray-300 text-xl rotate-90 sm:rotate-0 mb-1">→</div>
          <div class="text-xs text-orange-500 font-medium bg-orange-50 px-2 py-0.5 rounded-full border border-orange-200">
            loop if fail
          </div>
          <div class="text-gray-300 text-xl rotate-90 sm:rotate-0 mt-1 opacity-0">↩</div>
        </div>

        <div class="flex flex-col items-center text-center w-full sm:w-auto">
          <div class="w-16 h-16 bg-blue-100 rounded-full flex items-center justify-center text-2xl mb-2">📝</div>
          <div class="font-semibold text-gray-800">Content Builder</div>
          <div class="text-xs text-gray-500 mt-1 max-w-[120px]">Turns research into a structured Markdown course</div>
        </div>

        <div class="flex items-center text-gray-300 text-xl rotate-90 sm:rotate-0">→</div>

        <div class="flex flex-col items-center text-center w-full sm:w-auto">
          <div class="w-16 h-16 bg-green-100 rounded-full flex items-center justify-center text-2xl mb-2">🎓</div>
          <div class="font-semibold text-gray-800">Your Course</div>
          <div class="text-xs text-gray-500 mt-1 max-w-[120px]">Ready to read in the interactive player</div>
        </div>
      </div>

      <!-- Loop annotation -->
      <div class="mt-6 p-3 bg-orange-50 border border-orange-100 rounded-lg text-sm text-orange-800 text-center">
        The <strong>Researcher → Judge</strong> loop runs up to 3 times. Each time the Judge fails the research, it gives specific feedback so the Researcher can improve.
      </div>
    </div>

    <!-- Agent details -->
    <div class="space-y-4 mb-8">
      <h2 class="text-lg font-semibold text-gray-900">Agent Details</h2>

      <div class="card">
        <div class="flex items-start space-x-4">
          <div class="w-10 h-10 bg-purple-100 rounded-lg flex items-center justify-center text-xl flex-shrink-0">🔍</div>
          <div>
            <h3 class="font-semibold text-gray-900">Researcher Agent</h3>
            <p class="text-sm text-gray-600 mt-1">
              A <strong>ReAct agent</strong> (Reason + Act) that iteratively searches Wikipedia and synthesizes findings. It performs at least 3 searches per iteration, covering the main topic, subtopics, history, and applications. On retry iterations, it receives the Judge's specific feedback and targets the identified gaps.
            </p>
            <div class="mt-2 flex flex-wrap gap-2">
              <span class="text-xs bg-purple-50 text-purple-700 px-2 py-1 rounded-full border border-purple-100">ReAct loop</span>
              <span class="text-xs bg-purple-50 text-purple-700 px-2 py-1 rounded-full border border-purple-100">Wikipedia tool</span>
              <span class="text-xs bg-purple-50 text-purple-700 px-2 py-1 rounded-full border border-purple-100">No API key needed</span>
            </div>
          </div>
        </div>
      </div>

      <div class="card">
        <div class="flex items-start space-x-4">
          <div class="w-10 h-10 bg-amber-100 rounded-lg flex items-center justify-center text-xl flex-shrink-0">⚖️</div>
          <div>
            <h3 class="font-semibold text-gray-900">Judge Agent</h3>
            <p class="text-sm text-gray-600 mt-1">
              Uses <strong>structured output</strong> to return a guaranteed <code>{"status": "pass"|"fail", "feedback": "..."}</code> JSON object. It evaluates the research across five dimensions: completeness, depth, accuracy, structure, and breadth. A "fail" verdict includes specific guidance that is fed directly into the next Researcher iteration.
            </p>
            <div class="mt-2 flex flex-wrap gap-2">
              <span class="text-xs bg-amber-50 text-amber-700 px-2 py-1 rounded-full border border-amber-100">Structured output</span>
              <span class="text-xs bg-amber-50 text-amber-700 px-2 py-1 rounded-full border border-amber-100">5-dimension rubric</span>
              <span class="text-xs bg-amber-50 text-amber-700 px-2 py-1 rounded-full border border-amber-100">Pass / Fail + feedback</span>
            </div>
          </div>
        </div>
      </div>

      <div class="card">
        <div class="flex items-start space-x-4">
          <div class="w-10 h-10 bg-blue-100 rounded-lg flex items-center justify-center text-xl flex-shrink-0">📝</div>
          <div>
            <h3 class="font-semibold text-gray-900">Content Builder Agent</h3>
            <p class="text-sm text-gray-600 mt-1">
              Transforms the final approved research into a <strong>full structured course in Markdown</strong>. The output always includes an overview, learning objectives, 5 modules (foundations → core → advanced → applications → summary), a quiz with answers, a glossary, and further reading.
            </p>
            <div class="mt-2 flex flex-wrap gap-2">
              <span class="text-xs bg-blue-50 text-blue-700 px-2 py-1 rounded-full border border-blue-100">Markdown output</span>
              <span class="text-xs bg-blue-50 text-blue-700 px-2 py-1 rounded-full border border-blue-100">5-module structure</span>
              <span class="text-xs bg-blue-50 text-blue-700 px-2 py-1 rounded-full border border-blue-100">8 000 token budget</span>
            </div>
          </div>
        </div>
      </div>
    </div>

    <!-- LangGraph state machine -->
    <div class="card mb-8">
      <h2 class="text-lg font-semibold text-gray-900 mb-4">LangGraph State Machine</h2>
      <pre class="bg-gray-900 text-gray-100 p-4 rounded-lg text-xs overflow-x-auto leading-relaxed">CourseState:
  topic              → the user's input topic
  research_findings  → synthesized Wikipedia research
  judge_status       → "pass" | "fail" | ""
  judge_feedback     → guidance for next iteration
  course_content     → final Markdown course
  iteration          → loop counter (max 3)
  messages           → append-only message history

Graph:
  START → researcher → judge → [conditional route]
                                  ├─ pass or iter ≥ 3 → content_builder → END
                                  └─ fail            → researcher  (loop)</pre>
    </div>

    <!-- Live streaming -->
    <div class="card mb-8">
      <h2 class="text-lg font-semibold text-gray-900 mb-4">Real-Time Streaming</h2>
      <p class="text-sm text-gray-600 mb-4">
        The course builder view uses <strong>Server-Sent Events (SSE)</strong> to stream agent activity live to your browser as it happens. There is no polling — the server pushes each event as soon as it occurs inside the LangGraph pipeline.
      </p>
      <div class="overflow-x-auto">
        <table class="w-full text-sm">
          <thead>
            <tr class="border-b border-gray-200 text-left">
              <th class="pb-2 pr-4 font-medium text-gray-600">Event type</th>
              <th class="pb-2 font-medium text-gray-600">When it fires</th>
            </tr>
          </thead>
          <tbody class="text-gray-600">
            <tr v-for="ev in sseEvents" :key="ev.type" class="border-b border-gray-100">
              <td class="py-2 pr-4 font-mono text-xs text-blue-700">{{ ev.type }}</td>
              <td class="py-2 text-xs">{{ ev.description }}</td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>

    <!-- Tech stack -->
    <div class="card mb-8">
      <h2 class="text-lg font-semibold text-gray-900 mb-4">Tech Stack</h2>
      <div class="grid grid-cols-1 sm:grid-cols-2 gap-4">
        <div v-for="item in techStack" :key="item.name" class="flex items-start space-x-3">
          <div class="text-2xl flex-shrink-0">{{ item.icon }}</div>
          <div>
            <div class="font-medium text-gray-900 text-sm">{{ item.name }}</div>
            <div class="text-xs text-gray-500 mt-0.5">{{ item.description }}</div>
          </div>
        </div>
      </div>
    </div>

    <!-- FAQ -->
    <div class="card">
      <h2 class="text-lg font-semibold text-gray-900 mb-4">FAQ</h2>
      <div class="space-y-3">
        <div v-for="(faq, i) in faqs" :key="i" class="border border-gray-100 rounded-lg overflow-hidden">
          <button
            @click="openFaq = openFaq === i ? null : i"
            class="w-full text-left px-4 py-3 text-sm font-medium text-gray-800 hover:bg-gray-50 flex items-center justify-between transition-colors"
          >
            <span>{{ faq.q }}</span>
            <span class="text-gray-400 ml-4 flex-shrink-0">{{ openFaq === i ? '▲' : '▼' }}</span>
          </button>
          <div v-if="openFaq === i" class="px-4 pb-4 text-sm text-gray-600 border-t border-gray-100 pt-3">
            {{ faq.a }}
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref } from 'vue'

const openFaq = ref(null)

const sseEvents = [
  { type: 'start', description: 'Generation begins; course record created in the database' },
  { type: 'agent_start', description: 'An agent node begins executing (researcher, judge, or content_builder)' },
  { type: 'tool_call', description: 'The researcher issues a Wikipedia search query' },
  { type: 'tool_result', description: 'Wikipedia returns results; a summary is sent to the browser' },
  { type: 'judge_result', description: 'Judge emits its structured pass/fail verdict and feedback' },
  { type: 'content_stream', description: 'Individual token chunks stream from the content builder in real time' },
  { type: 'complete', description: 'All agents finished; course saved to the database' },
  { type: 'error', description: 'An unhandled exception occurred; the course is marked as failed' },
]

const techStack = [
  { icon: '🔗', name: 'LangGraph', description: 'Stateful multi-agent orchestration with explicit typed state and conditional edges' },
  { icon: '🤖', name: 'OpenAI GPT-4o', description: 'Powers all three agents — ReAct reasoning, structured output judgement, and long-form course generation' },
  { icon: '🌐', name: 'Wikipedia', description: 'Free knowledge source used by the researcher — no API key required' },
  { icon: '⚡', name: 'FastAPI + SSE', description: 'Async Python API with Server-Sent Events for real-time streaming to the browser' },
  { icon: '🗄️', name: 'SQLite (async)', description: 'Lightweight embedded database via SQLAlchemy async + aiosqlite; stored on a Fly.io persistent volume' },
  { icon: '🛡️', name: 'JWT Auth', description: 'Bearer token authentication; first registered user automatically becomes admin' },
  { icon: '💚', name: 'Vue.js 3 + Pinia', description: 'Reactive frontend with Composition API, Pinia stores, and Vue Router' },
  { icon: '🎨', name: 'Tailwind CSS', description: 'Utility-first styling with no custom CSS files needed' },
  { icon: '🚀', name: 'Fly.io', description: 'Deploy as a single low-cost machine (~$3/mo) or as separate scalable backend + frontend apps' },
]

const faqs = [
  {
    q: 'Why does generation sometimes take a few minutes?',
    a: 'Each Wikipedia search is a real network request, and the ReAct agent may run 3–6 searches per iteration. With up to 3 judge iterations, plus the content builder generating 5 000+ tokens of course material, the total wall-clock time is typically 60–120 seconds depending on OpenAI response latency.',
  },
  {
    q: 'How many research iterations will it run?',
    a: 'The maximum is 3. If the judge passes the research on the first try, only one iteration runs. If the judge keeps failing it, it loops up to 3 times and then proceeds to content building regardless, using whatever research it has gathered.',
  },
  {
    q: 'Can I use a different OpenAI model?',
    a: 'Yes — change the model name in each agent file (researcher.py, judge.py, content_builder.py) or add a MODEL setting to config.py. gpt-4o-mini works well for the researcher and judge at much lower cost; gpt-4o is recommended for the content builder to get high-quality long-form output.',
  },
  {
    q: 'Is my API key stored in the database?',
    a: 'No. The API key is only read from the environment variable OPENAI_API_KEY at runtime and never written to the database or logs.',
  },
  {
    q: 'What happens if generation fails mid-way?',
    a: 'The error is caught in the SSE handler, the course record is updated to status "failed" in the database, and an error event is streamed to your browser. You can simply try generating the course again.',
  },
  {
    q: 'How does progress tracking work in the course player?',
    a: 'Progress (which sections you have marked complete and your current position) is saved to localStorage in your browser, keyed by course ID. It persists between page reloads but is local to your device.',
  },
  {
    q: 'What is the difference between the single-machine and scalable deploy options?',
    a: 'The single-machine option (fly-single.toml) runs everything on one shared-cpu-1x Fly.io machine for about $3–5/month, with the FastAPI backend serving the compiled Vue frontend as static files. The scalable option deploys a beefier backend and a separate nginx frontend as two independent Fly.io apps that auto-scale independently.',
  },
]
</script>
