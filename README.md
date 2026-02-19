# Course Creator

An AI-powered course creation system built with **LangGraph**, **OpenAI GPT-4o**, and **FastAPI** — a competing implementation of the Google ADK multi-agent course creation lab.

## Architecture

```
Topic Input → Researcher Agent (Wikipedia) → Judge Agent → Content Builder Agent → Markdown Course
                       ↑                           |
                       └──── feedback loop ────────┘ (up to 3 iterations)
```

**Backend:** FastAPI + LangGraph + OpenAI GPT-4o + SQLite
**Frontend:** Vue.js 3 + Pinia + Tailwind CSS
**Deploy:** Fly.io (scalable or single low-cost machine)

## Quick Start

### Prerequisites
- Python 3.12+
- Node.js 20+
- An Anthropic API key

### Local Development

1. **Clone and configure:**
   ```bash
   cp .env.example .env
   # Edit .env and add your ANTHROPIC_API_KEY
   ```

2. **Start backend:**
   ```bash
   cd backend
   python -m venv .venv && source .venv/bin/activate
   pip install -r requirements.txt
   uvicorn app.main:app --reload
   # API available at http://localhost:8000
   ```

3. **Start frontend:**
   ```bash
   cd frontend
   npm install
   npm run dev
   # App available at http://localhost:5173
   ```

### Docker Compose (recommended)
```bash
cp .env.example .env  # add your API key
docker-compose up --build
# App: http://localhost:3000
# API: http://localhost:8000
```

## Usage

1. Open `http://localhost:5173`
2. Register an account (first user becomes admin)
3. Go to **Build Course** and enter a topic
4. Watch live agent progress: researcher → judge → (loop if needed) → content builder
5. View the generated course in Markdown
6. Admin users can view the **Admin** panel (users, logs, stats)

## Environment Variables

| Variable | Default | Description |
|---|---|---|
| `OPENAI_API_KEY` | required | Your OpenAI API key |
| `SECRET_KEY` | change me | JWT signing secret |
| `DATABASE_URL` | sqlite+aiosqlite:///./data/courses.db | Database URL |
| `CORS_ORIGINS` | localhost:5173,3000 | Allowed CORS origins |
| `MAX_RESEARCH_ITERATIONS` | 3 | Max researcher→judge loops |
| `DEBUG` | false | Enable SQLAlchemy echo |

## Deployment

### Option A: Single Low-Cost Machine (~$3–5/month)

One Fly.io machine runs both backend API and serves compiled frontend:

```bash
# Build frontend first
cd frontend && npm install && npm run build && cd ..

# Copy frontend build into backend context
cp -r frontend/dist backend/frontend/dist

# Deploy
fly deploy --config fly-single.toml
```

Set secrets:
```bash
fly secrets set OPENAI_API_KEY=sk-... SECRET_KEY=$(openssl rand -hex 32) --app course-creator
```

### Option B: Scalable (Backend + Frontend separate)

```bash
# Deploy backend
fly deploy --config fly.toml --app course-creator-backend

# Deploy frontend
fly deploy --config fly-frontend.toml --app course-creator-frontend

# Set secrets on backend
fly secrets set OPENAI_API_KEY=sk-... SECRET_KEY=$(openssl rand -hex 32) --app course-creator-backend
```

## Project Structure

```
course-creation/
├── backend/
│   ├── app/
│   │   ├── main.py              # FastAPI app, CORS, lifespan
│   │   ├── core/                # Config, DB, security, logging
│   │   ├── models/              # SQLAlchemy User, Course, GenerationLog
│   │   ├── agents/              # LangGraph workflow + individual agents
│   │   └── api/                 # Auth, courses, admin routes
│   ├── requirements.txt
│   └── Dockerfile
├── frontend/
│   ├── src/
│   │   ├── stores/              # Pinia auth + courses stores
│   │   ├── views/               # Login, Home, Builder, Detail, Admin, Cost
│   │   └── components/          # Navbar, AgentProgress, CourseCard
│   ├── package.json
│   └── Dockerfile
├── fly.toml                     # Scalable backend
├── fly-frontend.toml            # Scalable frontend
├── fly-single.toml              # Single-machine deploy
├── docker-compose.yml
└── docs/
    ├── ARCHITECTURE.md
    └── COST.md
```

## API Endpoints

| Method | Path | Description |
|---|---|---|
| POST | `/api/v1/auth/register` | Register new user |
| POST | `/api/v1/auth/login` | Login → JWT token |
| GET | `/api/v1/auth/me` | Current user |
| POST | `/api/v1/courses/generate` | Generate course (SSE stream) |
| GET | `/api/v1/courses/` | List user's courses |
| GET | `/api/v1/courses/{id}` | Get course detail |
| DELETE | `/api/v1/courses/{id}` | Delete course |
| GET | `/api/v1/admin/users` | List all users (admin) |
| GET | `/api/v1/admin/stats` | System statistics (admin) |
| GET | `/api/v1/admin/logs` | Agent logs (admin) |

## Comparison with Google ADK Lab

| Feature | Google ADK Lab | This Implementation |
|---|---|---|
| Orchestration | Google ADK | LangGraph StateGraph |
| LLM | Gemini | OpenAI GPT-4o |
| Search | Google Search API | Wikipedia (no API key) |
| Deploy | Google Cloud Run | Fly.io |
| Backend | Flask/FastAPI | FastAPI + SSE streaming |
| Frontend | — | Vue.js 3 + Tailwind |
| Auth | — | JWT + bcrypt |
| DB | — | SQLite (async) |
