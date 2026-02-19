# Deployment Guide — Fly.io

Two deployment options are available. Choose based on budget and traffic needs.

| | Option A — Single Machine | Option B — Scalable |
|---|---|---|
| **Cost** | ~$3–8/mo | ~$10–25/mo |
| **Config file** | `fly-single.toml` | `fly.toml` + `fly-frontend.toml` |
| **Dockerfile** | `Dockerfile.single` | `Dockerfile.backend` + `Dockerfile.frontend` |
| **How it works** | FastAPI serves both API and compiled Vue frontend | Separate backend app + nginx frontend app |
| **Best for** | Personal projects, demos, low traffic | Production, multiple users, independent scaling |

---

## Prerequisites

### 1. Install flyctl

```bash
# macOS
brew install flyctl

# Linux
curl -L https://fly.io/install.sh | sh

# Windows (PowerShell)
pwsh -Command "iwr https://fly.io/install.ps1 -useb | iex"
```

### 2. Create a Fly.io account and log in

```bash
fly auth signup   # new account
# — or —
fly auth login    # existing account
```

### 3. Verify you're logged in

```bash
fly auth whoami
```

---

## Option A — Single Machine (~$3–8/mo)

One Fly.io app runs everything: the Python backend builds the Vue frontend at image build
time (via a multi-stage Docker build) and serves it as static files alongside the API.

```
Internet → fly.io machine
              ├── GET /api/...   → FastAPI
              └── GET /*         → Vue static files (served by FastAPI StaticFiles)
```

### Step 1 — Create the app

```bash
# From the project root
fly apps create alcivartech-course-creator
```

> **App name must be globally unique.** If `course-creator` is taken, choose something
> like `course-creator-yourname`. Then update the `app` field in `fly-single.toml` to match.

### Step 2 — Create a persistent volume for the SQLite database

```bash
fly volumes create course_data_single \
  --app alcivartech-course-creator \
  --region iad \
  --size 1
```

> `iad` = Washington DC. Other options: `lax` (LA), `ord` (Chicago), `lhr` (London),
> `fra` (Frankfurt), `nrt` (Tokyo). Pick the region closest to your users.
> Run `fly platform regions` to see all options.

### Step 3 — Set secrets

```bash
fly secrets set \
  OPENAI_API_KEY="sk-..." \
  SECRET_KEY="$(openssl rand -hex 32)" \
  --app alcivartech-course-creator
```

> Never put secrets in `fly-single.toml` — they would be committed to version control.
> `openssl rand -hex 32` generates a cryptographically random JWT signing secret.

### Step 4 — Deploy

```bash
# From the project root
fly deploy --config fly-single.toml
```

Fly.io will:
1. Build `Dockerfile.single` (multi-stage: Node builds Vue, Python copies the dist)
2. Push the image to the Fly.io registry
3. Create a machine in your chosen region
4. Start the app and run the health check at `/api/v1/health`

First deploy takes ~3–5 minutes (Docker layer cache is cold). Subsequent deploys are faster.

### Step 5 — Open the app

```bash
fly open --app alcivartech-course-creator
```

The app is live at `https://alcivartech-course-creator.fly.dev`.

### Step 6 — Verify

```bash
# Check machine status
fly status --app alcivartech-course-creator

# Tail live logs
fly logs --app alcivartech-course-creator

# Check the health endpoint
curl https://alcivartech-course-creator.fly.dev/api/v1/health
```

---

## Option B — Scalable (Two Apps)

Two independent Fly.io apps: a backend API app and an nginx frontend app. Each can be
scaled independently. The frontend proxies API calls to the backend over Fly.io's private
internal network (no public internet hop between them).

```
Internet → alcivartech-course-creator-frontend.fly.dev (nginx)
              ├── GET /api/...  → proxied to alcivartech-course-creator-backend.internal:8000
              └── GET /*        → Vue static files
```

### Step 1 — Create both apps

```bash
fly apps create alcivartech-course-creator-backend
fly apps create alcivartech-course-creator-frontend
```

> If either name is taken, update the `app` field in the corresponding `.toml` file
> **and** update the `BACKEND_URL` build arg in `fly-frontend.toml` to match the
> backend app name: `http://<your-backend-app-name>.internal:8000`

### Step 2 — Create a persistent volume for the backend

```bash
fly volumes create course_data \
  --app alcivartech-course-creator-backend \
  --region iad \
  --size 3
```

### Step 3 — Set secrets on the backend

```bash
fly secrets set \
  OPENAI_API_KEY="sk-..." \
  SECRET_KEY="$(openssl rand -hex 32)" \
  CORS_ORIGINS='["https://alcivartech-course-creator-frontend.fly.dev"]' \
  --app alcivartech-course-creator-backend
```

> Set `CORS_ORIGINS` to the **frontend** app's public URL so the browser's CORS policy
> allows requests from the frontend to the backend.

### Step 4 — Deploy the backend

```bash
# From the project root
fly deploy --config fly.toml
```

### Step 5 — Deploy the frontend

```bash
# From the project root
fly deploy --config fly-frontend.toml
```

The `Dockerfile.frontend` build arg `BACKEND_URL` is already set to
`http://alcivartech-course-creator-backend.internal:8000` in `fly-frontend.toml`. This uses Fly.io's
[private network](https://fly.io/docs/networking/private-networking/) — the frontend
nginx reaches the backend without going through the public internet.

### Step 6 — Open the app

```bash
fly open --app alcivartech-course-creator-frontend
```

### Step 7 — Verify both apps

```bash
fly status --app alcivartech-course-creator-backend
fly status --app alcivartech-course-creator-frontend

fly logs --app alcivartech-course-creator-backend
fly logs --app alcivartech-course-creator-frontend

curl https://alcivartech-course-creator-backend.fly.dev/api/v1/health
```

---

## Managing Secrets

View current secrets (names only — values are never shown):
```bash
fly secrets list --app alcivartech-course-creator
```

Update a secret:
```bash
fly secrets set OPENAI_API_KEY="sk-new-key" --app alcivartech-course-creator
```

Remove a secret:
```bash
fly secrets unset SOME_SECRET --app alcivartech-course-creator
```

---

## Updating the App

After making code changes, redeploy with the same command used for the initial deploy:

```bash
# Option A
fly deploy --config fly-single.toml

# Option B — redeploy whichever changed
fly deploy --config fly.toml          # backend changed
fly deploy --config fly-frontend.toml # frontend changed
```

Fly.io performs a rolling deploy: a new machine starts and passes health checks before
the old one is stopped, so there is no downtime.

---

## Scaling

### Vertical scaling (bigger machine)

Edit the `[[vm]]` section in the relevant `.toml` file and redeploy:

```toml
[[vm]]
  size = "shared-cpu-4x"   # was shared-cpu-2x
  memory = "2gb"
```

### Horizontal scaling (more machines)

```bash
# Option B backend — run 2 machines at all times
fly scale count 2 --app alcivartech-course-creator-backend
```

### Auto-stop behaviour

Both Option A and B have `auto_stop_machines = "stop"` enabled. Machines stop after ~5
minutes of inactivity and restart automatically on the next request (~1–2 second cold
start). This significantly reduces cost for low-traffic apps.

To disable auto-stop (always-on):
```bash
fly scale count 1 --app alcivartech-course-creator        # Option A
# and set in fly-single.toml:
#   auto_stop_machines = false
#   min_machines_running = 1
```

---

## Database — SQLite on a Persistent Volume

The SQLite database is stored at `/app/data/courses.db` inside the machine, backed by the
Fly.io persistent volume you created in Step 2.

### Inspect the database

```bash
fly ssh console --app alcivartech-course-creator
# Inside the machine:
sqlite3 /app/data/courses.db ".tables"
sqlite3 /app/data/courses.db "SELECT username, is_admin, created_at FROM users;"
```

### Take a backup

```bash
fly ssh console --app alcivartech-course-creator --command \
  "sqlite3 /app/data/courses.db .dump" > backup-$(date +%Y%m%d).sql
```

### Restore a backup

```bash
cat backup-20260101.sql | fly ssh console --app alcivartech-course-creator --command \
  "sqlite3 /app/data/courses.db"
```

---

## Logs

```bash
# Live tail
fly logs --app alcivartech-course-creator

# With timestamps (useful for debugging)
fly logs --app alcivartech-course-creator | grep ERROR

# JSON app logs are written to /app/logs/ inside the machine
fly ssh console --app alcivartech-course-creator --command "tail -f /app/logs/app.log"
fly ssh console --app alcivartech-course-creator --command "tail -f /app/logs/agents.log"
```

---

## Custom Domain

```bash
# Add a certificate for your domain
fly certs add yourcourse.com --app alcivartech-course-creator

# Fly.io will tell you what DNS record to create (usually a CNAME or A record)
fly certs show yourcourse.com --app alcivartech-course-creator
```

Once DNS propagates, Fly.io automatically provisions and renews a TLS certificate via
Let's Encrypt.

---

## Teardown

```bash
# Destroy an app (irreversible — deletes machines, volumes, secrets)
fly apps destroy alcivartech-course-creator

# Just destroy the volume (data only)
fly volumes destroy <volume-id> --app alcivartech-course-creator
# Find volume IDs with:
fly volumes list --app alcivartech-course-creator
```

---

## Troubleshooting

### Deploy fails at health check

The health check hits `GET /api/v1/health` after the machine starts. If it fails:

```bash
fly logs --app alcivartech-course-creator   # look for startup errors
fly status --app alcivartech-course-creator # check machine state
```

Common causes:
- Missing `OPENAI_API_KEY` secret — the app starts but agents will fail, not the health check
- Database volume not mounted — check `fly volumes list`
- Out of memory — upgrade from `shared-cpu-1x` to `shared-cpu-2x` in the `.toml`

### `fly deploy` says "app not found"

The app name in the `.toml` doesn't match a real app in your account. Either:
```bash
fly apps create <name-in-toml>   # create it
# — or update the `app = "..."` line in the .toml to match an existing app
```

### Frontend shows blank page / 404 on refresh (Option A)

FastAPI's `StaticFiles(html=True)` handles SPA routing by falling back to `index.html`.
If you see 404s, check that the `FRONTEND_DIST_PATH` env is set and the directory exists:
```bash
fly ssh console --app alcivartech-course-creator --command "ls /app/frontend/dist"
```

### Frontend can't reach the backend (Option B)

The nginx proxy uses Fly.io's internal network (`*.internal`). Both apps must be in the
**same Fly.io organization**. Verify with:
```bash
fly orgs list
```
If they are in different orgs, private networking won't work and you'll need to use the
public backend URL instead.

### SSE connection drops after a few seconds (Option B)

The nginx timeout for SSE responses is set to 300 seconds in `nginx.conf`
(`proxy_read_timeout 300s`). If you're seeing earlier drops, check if a load balancer or
CDN in front of Fly.io is imposing a shorter timeout.

### `openssl` not available on Windows

Use an alternative to generate the `SECRET_KEY`:
```powershell
# PowerShell
[System.Convert]::ToBase64String((1..32 | ForEach-Object { [byte](Get-Random -Max 256) }))
```

---

## Canary Deploy with Evaluation Gating

Before promoting code to production you can run the evaluation suite against a separate canary
app. If the average score meets the threshold, production is updated automatically. If it fails,
production is left untouched.

```
Your machine
  │
  ├── fly deploy --config fly-canary.toml    → canary app (isolated)
  ├── export test set from production DB
  ├── import test set into canary DB
  ├── POST /eval/runs (trigger eval on canary)
  ├── stream results, compute avg score
  │
  ├── avg >= threshold ──→ fly deploy --config fly-single.toml  (production promoted)
  └── avg <  threshold ──→ exit 1 (production unchanged)
```

### Step 1 — One-time canary setup

```bash
# Create the canary app
fly apps create alcivartech-course-creator-canary

# Create its persistent volume (1GB is enough for eval data)
fly volumes create course_data_canary \
  --app alcivartech-course-creator-canary \
  --region iad \
  --size 1

# Set secrets on the canary app (same values as production)
fly secrets set \
  OPENAI_API_KEY="sk-..." \
  SECRET_KEY="$(openssl rand -hex 32)" \
  EVAL_API_KEY="$(openssl rand -hex 24)" \
  --app alcivartech-course-creator-canary

# Note the EVAL_API_KEY value — you'll need it when running the deploy script.
```

### Step 2 — Create an eval test set in production

Log in to your app at `https://alcivartech-course-creator.fly.dev`, go to
**Admin → Evaluation → New Test Set**, generate cases, then run **Golden Answers** to populate
reference outputs. Note the test set UUID from the URL or the dashboard.

### Step 3 — Run the canary deploy script

```bash
# Required
export TEST_SET_ID="<uuid-from-step-2>"
export ADMIN_TOKEN="<your-production-admin-jwt>"
export EVAL_API_KEY="<value-you-set-in-step-1>"
export ADMIN_PASSWORD="<canary-admin-password>"

# Optional tuning
export THRESHOLD="7.0"          # avg score required to pass (0-10)
export RUNS_PER_CASE="1"        # increase to 3 for more reliable gating
export ADMIN_USERNAME="admin"   # canary admin username (default: admin)

bash scripts/eval-deploy.sh
```

The script:
1. Deploys new code to `alcivartech-course-creator-canary`
2. Waits for the health check to pass
3. Exports the test set from production
4. Imports it into the canary DB
5. Authenticates with the canary app and starts an eval run
6. Streams live per-case scores to stdout
7. Checks the `pass-fail` gate endpoint
8. If passed: deploys to `alcivartech-course-creator` (production)
9. If failed: exits with code 1, production unchanged

### Dry-run (skip production deploy)

```bash
SKIP_PROD=1 bash scripts/eval-deploy.sh
```

### Canary volume size

The 1GB canary volume stores the SQLite DB for the eval session only. If you run many large
test sets, increase it:

```bash
# Destroy the old volume first (you'll lose its data)
fly volumes list --app alcivartech-course-creator-canary
fly volumes destroy <volume-id> --app alcivartech-course-creator-canary
fly volumes create course_data_canary \
  --app alcivartech-course-creator-canary --region iad --size 3
```

---

## Environment Variable Reference

| Variable | Required | Description |
|---|---|---|
| `OPENAI_API_KEY` | Yes | OpenAI API key (`sk-...`) |
| `SECRET_KEY` | Yes | JWT signing secret — must be random and kept private |
| `DATABASE_URL` | No | Defaults to `sqlite+aiosqlite:///./data/courses.db` |
| `CORS_ORIGINS` | Option B | JSON array of allowed origins, e.g. `["https://yourapp.fly.dev"]` |
| `MAX_RESEARCH_ITERATIONS` | No | Max researcher→judge loops (default: 3) |
| `FRONTEND_DIST_PATH` | No | Override path to compiled Vue dist (set automatically by `Dockerfile.single`) |
| `DEBUG` | No | Enables SQLAlchemy query logging — do not use in production |
| `EVAL_JUDGE_MODEL` | No | Model for LLM-as-judge scoring (default: `gpt-4o-mini`) |
| `EVAL_API_KEY` | Canary script | Static key for `/eval/runs/{id}/pass-fail` — generate with `openssl rand -hex 24` |
