# Architecture Overview

## System Diagram

```
┌─────────────────────────────────────────────────────────────┐
│                     Frontend (Vue.js 3)                      │
│  ┌──────────┐  ┌──────────────┐  ┌────────┐  ┌──────────┐  │
│  │LoginView │  │CourseBuilder │  │HomeView│  │AdminView │  │
│  └──────────┘  └──────────────┘  └────────┘  └──────────┘  │
│                       ↕ SSE / REST                           │
└─────────────────────────────────────────────────────────────┘
                         ↕ HTTP/HTTPS
┌─────────────────────────────────────────────────────────────┐
│                    FastAPI Backend                            │
│  ┌────────────┐  ┌────────────┐  ┌────────────────────────┐ │
│  │ /auth      │  │ /courses   │  │ /admin                 │ │
│  │ register   │  │ generate   │  │ users, stats, logs     │ │
│  │ login, me  │  │ (SSE)      │  │                        │ │
│  └────────────┘  └─────┬──────┘  └────────────────────────┘ │
│                         │                                     │
│                    LangGraph Graph                            │
│  ┌──────────────────────────────────────────────────────┐   │
│  │  CourseState (TypedDict)                              │   │
│  │  START → researcher → judge → [route] → content_builder │ │
│  │                         ↑                            │   │
│  │                     feedback loop                    │   │
│  └──────────────────────────────────────────────────────┘   │
│                         │                                     │
│  ┌──────────────────────┴───────────────────────────────┐   │
│  │           SQLAlchemy (async) + SQLite                 │   │
│  │     User | Course | GenerationLog                     │   │
│  └──────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────┘
                         ↕ HTTPS
┌─────────────────────────────────────────────────────────────┐
│                   External Services                          │
│  ┌──────────────────┐       ┌──────────────────────────┐   │
│  │  Wikipedia API   │       │  OpenAI API              │   │
│  │  (no key needed) │       │  claude-sonnet-4-6       │   │
│  └──────────────────┘       └──────────────────────────┘   │
└─────────────────────────────────────────────────────────────┘
```

## LangGraph State Machine

```
CourseState:
  topic: str
  research_findings: str
  judge_status: "pass" | "fail" | ""
  judge_feedback: str
  course_content: str
  iteration: int (1-indexed after researcher runs)
  messages: list[BaseMessage]  (append-only via add_messages)

Graph edges:
  START ──────────────────────────► researcher_node
  researcher_node ────────────────► judge_node
  judge_node ─── route_after_judge:
      if status=="pass" OR iteration >= max_iterations ──► content_builder_node
      if status=="fail" AND iteration < max_iterations ──► researcher_node (loop)
  content_builder_node ───────────► END
```

### researcher_node
- Uses `create_react_agent(ChatOpenAI, [WikipediaQueryRun])`
- ReAct loop: think → search Wikipedia → think → search → synthesize
- Incorporates judge feedback from previous iterations to fill gaps
- Outputs: `research_findings` (string), increments `iteration`

### judge_node
- Uses `ChatOpenAI.with_structured_output(JudgeFeedback)`
- Evaluates completeness, depth, accuracy, structure, breadth
- Outputs: `judge_status` ("pass"/"fail"), `judge_feedback` (string)

### content_builder_node
- Standard `ChatOpenAI` with detailed course structure prompt
- Transforms `research_findings` into full Markdown course
- Outputs: `course_content` (Markdown string)

## SSE Event Flow

```
Client                              Server
  │                                    │
  ├─ POST /api/v1/courses/generate ───►│
  │                                    ├─ Creates Course record (status=running)
  │                                    ├─ Starts graph.astream_events()
  │◄── data: {"type":"start"} ─────────┤
  │◄── data: {"type":"agent_start"} ───┤  (researcher begins)
  │◄── data: {"type":"tool_call"} ─────┤  (Wikipedia search)
  │◄── data: {"type":"tool_result"} ───┤  (search result)
  │◄── data: {"type":"agent_end"} ─────┤  (researcher done)
  │◄── data: {"type":"agent_start"} ───┤  (judge begins)
  │◄── data: {"type":"judge_result"} ──┤  (verdict + feedback)
  │◄── [loop if fail] ─────────────────┤
  │◄── data: {"type":"content_stream"} ┤  (streaming tokens)
  │◄── data: {"type":"complete"} ──────┤  (course done)
  │                                    ├─ Updates Course record (status=completed)
```

## Authentication Flow

```
Register: POST /auth/register → bcrypt hash → User in DB → 201
Login:    POST /auth/login (form) → verify password → JWT (24h) → 200
Auth:     All protected routes → OAuth2PasswordBearer → decode JWT → User
```

## Database Schema

```sql
users
  id          TEXT PRIMARY KEY  (uuid4)
  email       TEXT UNIQUE
  username    TEXT UNIQUE
  hashed_password TEXT
  is_admin    BOOLEAN DEFAULT FALSE
  is_active   BOOLEAN DEFAULT TRUE
  created_at  DATETIME

courses
  id          TEXT PRIMARY KEY  (uuid4)
  user_id     TEXT REFERENCES users(id)
  topic       TEXT
  research_findings TEXT
  judge_feedback_json TEXT
  course_content TEXT
  status      TEXT  -- pending|running|completed|failed
  iterations  INTEGER
  input_tokens INTEGER
  output_tokens INTEGER
  estimated_cost_usd REAL
  created_at  DATETIME
  completed_at DATETIME

generation_logs
  id          INTEGER PRIMARY KEY AUTOINCREMENT
  course_id   TEXT REFERENCES courses(id)
  agent       TEXT
  message     TEXT
  level       TEXT
  timestamp   DATETIME
```

## Comparison: LangGraph vs Google ADK

| Aspect | Google ADK | LangGraph |
|---|---|---|
| **Orchestration paradigm** | Agent-to-agent routing via ADK runners | Explicit StateGraph with typed state |
| **State management** | Implicit via session | Explicit TypedDict, immutable updates |
| **Streaming** | ADK event stream | `astream_events(version="v2")` |
| **Tool integration** | Google-native tools | LangChain tool ecosystem |
| **Structured output** | Gemini JSON mode | `with_structured_output(Pydantic)` |
| **Debugging** | Cloud Trace | LangSmith (optional) or local logs |
| **Vendor lock-in** | Google Cloud | None — works anywhere |
| **Cost transparency** | GCP billing | OpenAI token-level tracking |
