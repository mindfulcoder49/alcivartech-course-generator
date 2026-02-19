# Evaluation System Plan

This document describes the proposed evaluation system for the LangGraph course creation pipeline,
adapted from the Google ADK evaluation lab. It covers the full architecture, identified
discrepancies between the Google approach and this implementation, and a phased implementation
roadmap.

---

## Discrepancies Between the Google ADK Lab and This Implementation

These are concrete mismatches you should understand before implementation begins.

### 1. Agents are graph nodes, not HTTP services

**Google approach:** Each agent is deployed as a separate Cloud Run service, addressable by URL.
Evaluation hits each endpoint independently with HTTP requests.

**This implementation:** All three agents (`researcher_node`, `judge_node`, `content_builder_node`)
are async Python functions compiled into a single LangGraph `StateGraph`. There is no per-agent
HTTP surface to call.

**Required adaptation:** Add dedicated API endpoints under `/api/v1/eval/` that call each agent
function directly, bypassing the full graph:

```
POST /api/v1/eval/invoke/researcher       { topic }
POST /api/v1/eval/invoke/judge            { topic, research_findings }
POST /api/v1/eval/invoke/content-builder  { topic, research_findings }
POST /api/v1/eval/invoke/full-pipeline    { topic }
```

---

### 2. Different input signatures per agent type

**Researcher** takes only a `topic` string.
**Judge** takes `topic` + `research_findings`.
**ContentBuilder** takes `topic` + `research_findings`.

A single test case format cannot cover all three. Two strategies exist for populating
`research_findings` in judge/content-builder test cases:

| Strategy | Pros | Cons |
|---|---|---|
| **A — Static:** test creator generates synthetic `research_findings` alongside the topic | Fast, deterministic, no extra API calls | Research may not reflect what the real researcher agent would produce |
| **B — Dynamic:** run the researcher agent first, store the real output, then use that as input to judge/content-builder | Realistic end-to-end | Doubles API calls; researcher output varies on re-run |

**Recommended:** Use Strategy B (dynamic) for golden answer generation (once, offline), and
Strategy A (static synthetic) for the test creator's initial case generation. The admin can edit
cases in the UI before golden answers are locked in.

---

### 3. Tool call trace extraction

**Google approach:** Cloud Run agents return a structured response that includes tool call history.

**This implementation:** `create_react_agent` from LangGraph returns a `messages` list that
includes `AIMessage` objects with a `tool_calls` attribute and `ToolMessage` objects with results.
Extracting the trace requires iterating `result["messages"]`:

```python
tool_calls = []
for msg in result["messages"]:
    if hasattr(msg, "tool_calls") and msg.tool_calls:
        for tc in msg.tool_calls:
            tool_calls.append({"name": tc["name"], "query": tc["args"].get("query", "")})
```

This is feasible. The eval endpoint for the researcher will return both the research summary and
the extracted tool call list. The scoring agent will evaluate query diversity and coverage.

---

### 4. Fly.io has no revision tags or traffic splitting

**Google approach:** Deploy new code as a zero-traffic revision, evaluate it, then promote to live
traffic — all within the same Cloud Run service.

**Fly.io reality:** Fly.io does not support revision tags or per-deployment traffic weights. Every
`fly deploy` to an app replaces the running machine(s).

**Required adaptation:** Use a separate canary Fly.io app (`alcivartech-course-creator-canary`)
for pre-deploy evaluation:

```
1. fly deploy --config fly-canary.toml          # deploy to canary app
2. scripts/run-eval.sh --target canary           # run eval suite against canary URL
3. if pass: fly deploy --config fly-single.toml  # promote to production
4. fly apps restart alcivartech-course-creator-canary  # or destroy it
5. if fail: exit 1 (do not touch production)
```

The canary app is identical to production but at a different hostname and with a separate volume.

---

### 5. LLM-as-judge model conflict

**Problem:** All three production agents use `gpt-4o`. If the eval scoring agent also uses
`gpt-4o`, it is evaluating its own outputs — it will almost always score them highly due to
in-context familiarity with its own generation style.

**Options:**

| Option | Notes |
|---|---|
| `gpt-4o-mini` | Different model, much cheaper (~60× cost reduction per eval call), still capable for 0–10 scoring |
| `claude-sonnet-4-6` | Genuinely different architecture; strong for comparative rubric scoring; requires `ANTHROPIC_API_KEY` |
| `gpt-4-turbo` | Similar to gpt-4o but earlier checkpoint |

**Recommended:** `gpt-4o-mini` as the default eval judge. It is fast, cheap, configurable, and
avoids the self-grading problem. Add `EVAL_JUDGE_MODEL` to config (default: `gpt-4o-mini`).

---

### 6. Test set storage: files vs database

**Google approach:** Test sets and golden answers are JSON files in Cloud Storage.

**This implementation:** The app already uses SQLite on a Fly.io persistent volume. Storing eval
data in SQLite is simpler (no extra infrastructure), survives restarts, and is queryable.

**Plan:** Store test sets in DB as primary, with export/import JSON endpoints for portability and
sharing between environments.

---

### 7. Test set accessibility during canary evaluation

**Problem:** Test sets live in the production DB. The canary app has its own isolated SQLite
volume with no data.

**Solution:** The deploy script calls a production API endpoint to export the selected test set
as JSON, then POST-imports it into the canary app before running eval:

```bash
# In eval-deploy.sh:
curl -H "Authorization: Bearer $ADMIN_TOKEN" \
  https://alcivartech-course-creator.fly.dev/api/v1/eval/export/$TEST_SET_ID > testset.json

curl -X POST -H "Authorization: Bearer $CANARY_TOKEN" \
  -d @testset.json \
  https://alcivartech-course-creator-canary.fly.dev/api/v1/eval/import
```

---

### 8. Non-determinism and single-run variance

LLM outputs vary per call. A single eval run can give a misleadingly high or low score due to
chance. The Google lab runs once for demos but production gates need reliability.

**Plan:** Add a `runs_per_case` parameter to eval runs (default: `1`). For deployment gates,
recommend `3`. Report mean ± std dev alongside the pass/fail decision.

---

### 9. Judge agent golden answer format is structured

For the researcher and content-builder, the golden answer is a freeform text string. For the
judge agent, the expected output is a Pydantic model: `{ "status": "pass"|"fail", "feedback": str }`.

Evaluation of judge output requires two sub-scores:
- **Status match:** binary (1 or 0) — did `actual.status == golden.status`?
- **Feedback quality:** 0–10 from the eval LLM — is the feedback useful and accurate?

The overall judge test case score should weight status match heavily (e.g. 0.7 × status_match +
0.3 × feedback_score), since getting the verdict wrong is a critical failure.

---

## Proposed Architecture

### New Database Models (`backend/app/models/eval.py`)

```
EvalTestSet
  id: uuid
  name: str
  description: str
  agent_type: "researcher" | "judge" | "content_builder" | "full_pipeline"
  created_by_user_id: FK(users.id)
  created_at: datetime

EvalTestCase
  id: uuid
  test_set_id: FK(eval_test_sets.id)
  input_json: JSON text   # { topic, research_findings? }
  golden_output: text     # expected agent output
  golden_metadata: JSON   # { expected_status: "pass"|"fail" } for judge tests
  notes: text             # admin-editable label/annotation
  created_at: datetime

EvalRun
  id: uuid
  test_set_id: FK
  status: "pending" | "running" | "completed" | "failed"
  threshold_score: float  # 0-10, configurable per run
  runs_per_case: int      # default 1
  actual_avg_score: float | null
  passed_threshold: bool | null
  triggered_by: "manual" | "deploy_script"
  created_at: datetime
  completed_at: datetime | null
  notes: text

EvalResult
  id: uuid
  eval_run_id: FK
  test_case_id: FK
  actual_output: text
  tool_calls_json: JSON   # list of { name, query } for researcher
  llm_score: float        # 0-10
  llm_reasoning: text
  latency_ms: int
  input_tokens: int
  output_tokens: int
  error: text | null
  created_at: datetime
```

---

### New Agent Files

#### `backend/app/agents/eval_test_creator.py`

One-shot test case generator using `gpt-4o` with `with_structured_output`. Returns N unique test
cases in a single LLM call. For researcher/full-pipeline tests: generates topics only. For
judge/content-builder tests: generates topics paired with synthetic research summaries.

```python
class GeneratedTestCase(BaseModel):
    topic: str
    research_findings: Optional[str] = None  # populated for judge/builder types
    notes: str  # brief description of what this case tests

class TestCaseList(BaseModel):
    cases: list[GeneratedTestCase]

async def generate_test_cases(agent_type: str, n: int) -> TestCaseList:
    ...
```

#### `backend/app/agents/eval_scorer.py`

LLM-as-judge scoring using `gpt-4o-mini` (configurable via `EVAL_JUDGE_MODEL`). Accepts actual
output + golden output and returns a numeric score with reasoning.

```python
class EvalScore(BaseModel):
    score: float     # 0.0 to 10.0
    reasoning: str

async def score_output(
    agent_type: str,
    input_data: dict,
    golden_output: str,
    actual_output: str,
    golden_metadata: Optional[dict] = None,
) -> EvalScore:
    ...
```

For judge agent type, `golden_metadata["expected_status"]` enables the status-match weighting
described in discrepancy 9.

---

### New API Routes (`backend/app/api/eval.py`)

All routes require admin authentication unless noted.

```
# Direct agent invocation (for eval test case execution)
POST /api/v1/eval/invoke/researcher         → ResearcherResult
POST /api/v1/eval/invoke/judge              → JudgeResult
POST /api/v1/eval/invoke/content-builder    → ContentBuilderResult
POST /api/v1/eval/invoke/full-pipeline      → FullPipelineResult

# Test set management
POST   /api/v1/eval/test-sets               → EvalTestSet
GET    /api/v1/eval/test-sets               → list[EvalTestSet]
GET    /api/v1/eval/test-sets/{id}          → EvalTestSet + cases
DELETE /api/v1/eval/test-sets/{id}

# Test case management within a set
POST   /api/v1/eval/test-sets/{id}/generate-cases   → triggers test creator agent (SSE)
POST   /api/v1/eval/test-sets/{id}/generate-golden  → runs agent on each case, stores golden output (SSE)
PATCH  /api/v1/eval/test-cases/{case_id}            → edit input, golden, notes
DELETE /api/v1/eval/test-cases/{case_id}

# Eval runs
POST   /api/v1/eval/runs                    → EvalRun (body: test_set_id, threshold, runs_per_case)
GET    /api/v1/eval/runs/{id}/stream        → SSE stream of per-case progress
GET    /api/v1/eval/runs                    → list[EvalRun]
GET    /api/v1/eval/runs/{id}              → EvalRun + results
GET    /api/v1/eval/runs/{id}/pass-fail     → { passed: bool, avg_score: float } (no auth, API key only)

# Import / export
GET    /api/v1/eval/export/{test_set_id}    → JSON file download
POST   /api/v1/eval/import                  → JSON upload → creates test set + cases
```

The `/pass-fail` endpoint uses a static API key (`EVAL_API_KEY` secret) rather than JWT, so the
deploy script can call it without a user account.

---

### New Frontend Views

#### `EvalView.vue` (route: `/admin/eval`)

Accessible from AdminView tab. Shows:
- List of test sets with agent type badges, case count, last run score
- "Create Test Set" button → name, description, agent type dropdown
- Per test set: "Generate Cases" (opens N input + runs test creator), "Generate Golden Answers",
  "Run Evaluation" (opens threshold + runs_per_case inputs), "Export JSON"
- Test case table with editable notes, golden output preview, delete button
- Import JSON upload

#### `EvalRunView.vue` (route: `/admin/eval/runs/:id`)

Real-time progress view during an eval run:
- Progress bar (cases completed / total)
- Per-case result rows: status spinner → score badge (color coded 0-10) + reasoning tooltip
- Summary card at top: avg score, pass/fail badge against threshold
- Costs (tokens used, estimated USD)

---

### Fly.io Canary Deploy Pipeline

#### `fly-canary.toml`

Identical to `fly-single.toml` except:
```toml
app = "alcivartech-course-creator-canary"

[env]
  CORS_ORIGINS = '["https://alcivartech-course-creator-canary.fly.dev"]'
```

Volume: `course_data_canary` (1GB). Must be created once:
```bash
fly volumes create course_data_canary --app alcivartech-course-creator-canary --region iad --size 1
```

Secrets: same as production (`fly secrets set` targeting the canary app).

#### `scripts/eval-deploy.sh`

```bash
#!/usr/bin/env bash
set -euo pipefail

PROD_APP="alcivartech-course-creator"
CANARY_APP="alcivartech-course-creator-canary"
TEST_SET_ID="${TEST_SET_ID:?must set TEST_SET_ID}"
THRESHOLD="${THRESHOLD:-7.0}"
PROD_TOKEN="${ADMIN_TOKEN:?must set ADMIN_TOKEN}"
CANARY_TOKEN=""

echo "=== Step 1: Deploy to canary ==="
fly deploy --config fly-canary.toml
fly status --app "$CANARY_APP"

echo "=== Step 2: Export test set from production ==="
curl -sf -H "Authorization: Bearer $PROD_TOKEN" \
  "https://${PROD_APP}.fly.dev/api/v1/eval/export/${TEST_SET_ID}" > /tmp/testset.json

echo "=== Step 3: Get canary admin token ==="
CANARY_TOKEN=$(curl -sf -X POST \
  "https://${CANARY_APP}.fly.dev/api/v1/auth/login" \
  -d "username=${ADMIN_USERNAME}&password=${ADMIN_PASSWORD}" \
  | jq -r .access_token)

echo "=== Step 4: Import test set into canary ==="
curl -sf -X POST \
  -H "Authorization: Bearer $CANARY_TOKEN" \
  -H "Content-Type: application/json" \
  --data @/tmp/testset.json \
  "https://${CANARY_APP}.fly.dev/api/v1/eval/import"

echo "=== Step 5: Start eval run on canary ==="
RUN_ID=$(curl -sf -X POST \
  -H "Authorization: Bearer $CANARY_TOKEN" \
  -H "Content-Type: application/json" \
  -d "{\"test_set_id\": \"$(jq -r .id /tmp/testset.json)\", \"threshold_score\": $THRESHOLD, \"triggered_by\": \"deploy_script\"}" \
  "https://${CANARY_APP}.fly.dev/api/v1/eval/runs" | jq -r .id)

echo "Eval run started: $RUN_ID"

echo "=== Step 6: Wait for eval run to complete ==="
while true; do
  STATUS=$(curl -sf \
    -H "Authorization: Bearer $CANARY_TOKEN" \
    "https://${CANARY_APP}.fly.dev/api/v1/eval/runs/${RUN_ID}" | jq -r .status)
  echo "  Status: $STATUS"
  [[ "$STATUS" == "completed" || "$STATUS" == "failed" ]] && break
  sleep 15
done

echo "=== Step 7: Check pass/fail ==="
RESULT=$(curl -sf \
  -H "X-Eval-Key: ${EVAL_API_KEY}" \
  "https://${CANARY_APP}.fly.dev/api/v1/eval/runs/${RUN_ID}/pass-fail")

echo "$RESULT" | jq .
PASSED=$(echo "$RESULT" | jq -r .passed)
AVG=$(echo "$RESULT" | jq -r .avg_score)

if [ "$PASSED" = "true" ]; then
  echo "=== PASS (avg=$AVG >= threshold=$THRESHOLD) — promoting to production ==="
  fly deploy --config fly-single.toml
  echo "Production deploy complete."
else
  echo "=== FAIL (avg=$AVG < threshold=$THRESHOLD) — NOT promoting to production ==="
  exit 1
fi
```

Usage:
```bash
ADMIN_TOKEN=... ADMIN_USERNAME=admin ADMIN_PASSWORD=... \
EVAL_API_KEY=... TEST_SET_ID=<uuid> THRESHOLD=7.0 \
bash scripts/eval-deploy.sh
```

---

## Implementation Roadmap

### Phase 1 — Data layer & agent invocation endpoints (no UI)

1. Create `backend/app/models/eval.py` with all four models
2. Register models in `backend/app/core/database.py` (`init_db` will create tables)
3. Create `backend/app/api/eval.py` with just the four invocation endpoints
   (`/invoke/researcher`, `/invoke/judge`, `/invoke/content-builder`, `/invoke/full-pipeline`)
4. Mount eval router in `main.py` at `/api/v1/eval`
5. Manual testing: verify each agent can be called in isolation

### Phase 2 — Test set CRUD & test creator agent

6. Create `backend/app/agents/eval_test_creator.py`
7. Add test set and test case CRUD endpoints + `generate-cases` (SSE)
8. Add `generate-golden` endpoint (SSE, runs each agent and stores output)
9. Test via curl / Postman: create a researcher test set with 5 cases

### Phase 3 — Eval scoring & run execution

10. Create `backend/app/agents/eval_scorer.py` with `gpt-4o-mini`
11. Add eval run POST + SSE stream endpoint
12. Add `/runs/{id}/pass-fail` (API key auth) + import/export endpoints
13. Add `EVAL_JUDGE_MODEL` and `EVAL_API_KEY` to `config.py` and `.env.example`

### Phase 4 — Admin UI

14. Create `EvalView.vue` and `EvalRunView.vue`
15. Add route `/admin/eval` to router (requiresAdmin)
16. Add "Evaluation" tab to `AdminView.vue`
17. Wire up SSE progress in `EvalRunView.vue`

### Phase 5 — Canary deploy pipeline

18. Create `fly-canary.toml`
19. Create `scripts/eval-deploy.sh`
20. Document in `docs/DEPLOY.md` under a new "Canary Deploy" section
21. End-to-end test: run `eval-deploy.sh` against a staging test set

---

## New Files Summary

| File | Purpose |
|---|---|
| `backend/app/models/eval.py` | EvalTestSet, EvalTestCase, EvalRun, EvalResult models |
| `backend/app/agents/eval_test_creator.py` | Generates N unique test cases in one LLM call |
| `backend/app/agents/eval_scorer.py` | LLM-as-judge scorer (gpt-4o-mini) |
| `backend/app/api/eval.py` | All eval API routes |
| `frontend/src/views/EvalView.vue` | Admin eval dashboard (test sets, cases, run history) |
| `frontend/src/views/EvalRunView.vue` | Real-time eval run progress view |
| `fly-canary.toml` | Canary app deploy config |
| `scripts/eval-deploy.sh` | Automated canary → prod promotion script |

---

## New Config Variables

| Variable | Required | Default | Description |
|---|---|---|---|
| `EVAL_JUDGE_MODEL` | No | `gpt-4o-mini` | Model used for LLM-as-judge scoring |
| `EVAL_API_KEY` | For deploy script | — | Static key for `/pass-fail` endpoint (no JWT) |

Add both to `.env.example`.

---

## Scoring Rubrics

### Researcher agent (0–10)

The eval LLM (gpt-4o-mini) compares actual research summary to the golden summary:

| Dimension | Weight |
|---|---|
| Topic coverage — are all major concepts present? | 40% |
| Factual accuracy — no invented claims | 30% |
| Depth — sufficient detail for course creation | 20% |
| Tool call quality — ≥3 searches, diverse queries | 10% |

### Judge agent (0–10)

| Dimension | Weight |
|---|---|
| Verdict correctness — actual.status matches golden.status | 70% |
| Feedback quality — actionable, specific, not generic | 30% |

### Content Builder agent (0–10)

| Dimension | Weight |
|---|---|
| Structure completeness — all required sections present | 30% |
| Content quality — accurate, educational, flows well | 40% |
| Formatting — proper Markdown, quiz questions, glossary | 15% |
| Length — each module ≥ 300 words | 15% |

### Full pipeline (0–10)

Average of content builder score (primary) plus a loop efficiency bonus:
- `score = content_score × 0.85 + efficiency_bonus × 0.15`
- `efficiency_bonus = 10 if iterations == 1 else (7 if iterations == 2 else 4)`

---

## Open Questions for You to Decide Before Implementation

1. **Canary volume size:** 1GB matches the single-machine config. If test runs generate many
   courses this will fill up. Recommend clearing the canary volume between runs or using 3GB.

2. **Who can run evals?** Currently scoped to admin users. Do non-admin users need read-only
   access to eval results?

3. **Threshold for the deploy gate:** `7.0` is the suggested default. Below 6 is clearly failing;
   above 8 is very high bar for creative LLM output. Confirm what threshold fits your quality bar.

4. **runs_per_case for the deploy gate:** Running each case 3× costs 3× the tokens and time but
   dramatically reduces false passes. Confirm acceptable cost/time per deploy.

5. **Should the canary app be persistent or ephemeral?** Keeping it always-running costs ~$3/mo
   but avoids cold-start delays. Destroying it after each eval run saves cost but each deploy
   needs a new machine provisioned.
