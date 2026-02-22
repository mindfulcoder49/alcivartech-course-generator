#!/usr/bin/env bash
# eval-deploy.sh — Deploy to canary, run evaluation suite, promote to production if passing.
#
# Usage:
#   bash scripts/eval-deploy.sh
#
# Config file (recommended):
#   Copy scripts/deploy.conf.example to scripts/deploy.conf and fill in your values.
#   The script sources it automatically. deploy.conf is gitignored.
#
# Environment variables (override config file):
#   EVAL_API_KEY     Static key matching EVAL_API_KEY secret on both apps
#   TEST_SET_ID      UUID of the eval test set (auto-fetched from gate if not set)
#   THRESHOLD        Pass score 0-10 (default: 7.0)
#   RUNS_PER_CASE    Repetitions per test case (default: 1)
#   ADMIN_USERNAME   Admin username on canary (default: alex)
#   ADMIN_PASSWORD   Admin password on canary (default: password)
#   SKIP_PROD        Set to "1" to run eval only without promoting to production
#
# Prerequisites:
#   - flyctl installed and logged in
#   - jq installed (brew install jq / apt install jq)
#   - Both alcivartech-course-creator and alcivartech-course-creator-canary apps created
#   - course_data_canary volume created on the canary app
#   - Secrets set on canary: OPENAI_API_KEY, SECRET_KEY, EVAL_API_KEY

set -euo pipefail

# ── Load config file ──────────────────────────────────────────────────────────
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CONF_FILE="${SCRIPT_DIR}/deploy.conf"
if [ -f "${CONF_FILE}" ]; then
  # shellcheck source=/dev/null
  source "${CONF_FILE}"
fi

# ── Config ────────────────────────────────────────────────────────────────────
PROD_APP="alcivartech-course-creator"
CANARY_APP="alcivartech-course-creator-canary"
PROD_HOST="https://${PROD_APP}.fly.dev"
CANARY_HOST="https://${CANARY_APP}.fly.dev"

EVAL_API_KEY="${EVAL_API_KEY:?ERROR: EVAL_API_KEY must be set}"
# TEST_SET_ID is optional — if not set, fetch the gate test set from production
TEST_SET_ID="${TEST_SET_ID:-}"
THRESHOLD="${THRESHOLD:-7.0}"
RUNS_PER_CASE="${RUNS_PER_CASE:-1}"
ADMIN_USERNAME="${ADMIN_USERNAME:-alex}"
ADMIN_PASSWORD="${ADMIN_PASSWORD:-password}"
SKIP_PROD="${SKIP_PROD:-0}"

# Colour helpers
RED='\033[0;31m'; GREEN='\033[0;32m'; YELLOW='\033[1;33m'; NC='\033[0m'
info()    { echo -e "${GREEN}[eval-deploy]${NC} $*"; }
warn()    { echo -e "${YELLOW}[eval-deploy]${NC} $*"; }
err()     { echo -e "${RED}[eval-deploy] ERROR:${NC} $*" >&2; }
die()     { err "$*"; exit 1; }

# ── Step 1: Deploy to canary ──────────────────────────────────────────────────
info "Step 1/7 — Deploying to canary app: ${CANARY_APP}"
fly deploy --config fly-canary.toml --app "${CANARY_APP}"

info "Waiting for canary health check…"
for i in {1..20}; do
  STATUS=$(curl -sf "${CANARY_HOST}/api/v1/health" 2>/dev/null | jq -r '.status' 2>/dev/null || echo "")
  if [ "$STATUS" = "ok" ]; then
    info "Canary is healthy."
    break
  fi
  if [ "$i" -eq 20 ]; then
    die "Canary health check timed out after 100s."
  fi
  sleep 5
done

# ── Step 2: Resolve test set ──────────────────────────────────────────────────
if [ -z "${TEST_SET_ID}" ]; then
  info "Step 2/7 — Fetching gate test set from production (no TEST_SET_ID provided)"
  GATE_RESP=$(curl -sf \
    -H "X-Eval-Key: ${EVAL_API_KEY}" \
    "${PROD_HOST}/api/v1/eval/gate") || die "Could not fetch gate test set. Is one configured in Admin → Evaluation?"
  TEST_SET_ID=$(echo "${GATE_RESP}" | jq -r '.id')
  GATE_NAME=$(echo "${GATE_RESP}" | jq -r '.name')
  [ -z "${TEST_SET_ID}" ] || [ "${TEST_SET_ID}" = "null" ] && die "Gate test set not configured on production. Set one in Admin → Evaluation."
  info "Using gate test set: '${GATE_NAME}' (${TEST_SET_ID})"
else
  info "Step 2/7 — Using provided TEST_SET_ID: ${TEST_SET_ID}"
fi

info "Exporting test set from production"
TESTSET_FILE="/tmp/eval-testset-${TEST_SET_ID:0:8}.json"

HTTP_STATUS=$(curl -sf -w "%{http_code}" -o "${TESTSET_FILE}" \
  -H "X-Eval-Key: ${EVAL_API_KEY}" \
  "${PROD_HOST}/api/v1/eval/export/${TEST_SET_ID}" || echo "000")

if [ "$HTTP_STATUS" != "200" ] && [ "$HTTP_STATUS" != "" ]; then
  # curl -sf with -w returns the code; on failure it may exit nonzero
  :
fi

if [ ! -s "${TESTSET_FILE}" ]; then
  die "Failed to export test set. Check EVAL_API_KEY and TEST_SET_ID."
fi
CASE_COUNT=$(jq '.cases | length' "${TESTSET_FILE}")
info "Exported ${CASE_COUNT} test cases."

# ── Step 3: Get canary admin token ────────────────────────────────────────────
info "Step 3/7 — Authenticating with canary"
if [ -z "${ADMIN_PASSWORD}" ]; then
  die "ADMIN_PASSWORD must be set to authenticate with the canary app."
fi

CANARY_TOKEN=$(curl -sf -X POST \
  -F "username=${ADMIN_USERNAME}" \
  -F "password=${ADMIN_PASSWORD}" \
  "${CANARY_HOST}/api/v1/auth/login" | jq -r '.access_token')

if [ -z "${CANARY_TOKEN}" ] || [ "${CANARY_TOKEN}" = "null" ]; then
  die "Could not obtain admin token from canary. Check ADMIN_USERNAME/ADMIN_PASSWORD."
fi
info "Canary token obtained."

# ── Step 4: Import test set into canary ───────────────────────────────────────
info "Step 4/7 — Importing test set into canary"
# Strip the 'id' field so canary generates a fresh UUID — avoids primary-key
# conflicts when the deploy script is run more than once.
IMPORT_PAYLOAD=$(jq 'del(.id) | .cases = [.cases[] | del(.id)]' "${TESTSET_FILE}")

IMPORT_TMPFILE=$(mktemp)
IMPORT_HTTP=$(curl -s -w "%{http_code}" -o "${IMPORT_TMPFILE}" -X POST \
  -H "Authorization: Bearer ${CANARY_TOKEN}" \
  -H "Content-Type: application/json" \
  --data "${IMPORT_PAYLOAD}" \
  "${CANARY_HOST}/api/v1/eval/import" || echo "000")
IMPORT_RESP=$(cat "${IMPORT_TMPFILE}"); rm -f "${IMPORT_TMPFILE}"

if [ "${IMPORT_HTTP}" != "201" ]; then
  die "Import failed (HTTP ${IMPORT_HTTP}): ${IMPORT_RESP}"
fi

CANARY_TS_ID=$(echo "${IMPORT_RESP}" | jq -r '.id')
if [ -z "${CANARY_TS_ID}" ] || [ "${CANARY_TS_ID}" = "null" ]; then
  die "Import response missing id: ${IMPORT_RESP}"
fi
info "Test set imported on canary as ${CANARY_TS_ID}."

# ── Step 5: Start eval run on canary ─────────────────────────────────────────
info "Step 5/7 — Starting eval run (threshold=${THRESHOLD}, runs_per_case=${RUNS_PER_CASE})"
RUN_RESP=$(curl -sf -X POST \
  -H "Authorization: Bearer ${CANARY_TOKEN}" \
  -H "Content-Type: application/json" \
  -d "{\"test_set_id\": \"${CANARY_TS_ID}\", \"threshold_score\": ${THRESHOLD}, \"runs_per_case\": ${RUNS_PER_CASE}, \"triggered_by\": \"deploy_script\"}" \
  "${CANARY_HOST}/api/v1/eval/runs")

RUN_ID=$(echo "${RUN_RESP}" | jq -r '.id')
if [ -z "${RUN_ID}" ] || [ "${RUN_ID}" = "null" ]; then
  die "Failed to create eval run: ${RUN_RESP}"
fi
info "Eval run created: ${RUN_ID}"

# ── Step 6: Trigger run execution and poll for completion ─────────────────────
info "Step 6/7 — Executing eval run (this may take several minutes)…"

# Trigger stream endpoint in background; it drives the actual execution
curl -s \
  -H "Authorization: Bearer ${CANARY_TOKEN}" \
  "${CANARY_HOST}/api/v1/eval/runs/${RUN_ID}/stream" \
  --no-buffer \
  | while IFS= read -r line; do
      DATA="${line#data: }"
      [ "$DATA" = "$line" ] && continue
      TYPE=$(echo "$DATA" | jq -r '.type' 2>/dev/null || echo "")
      case "$TYPE" in
        case_start) echo -n "  ." ;;
        case_done)
          SCORE=$(echo "$DATA" | jq -r '.score' 2>/dev/null || echo "?")
          echo " ${SCORE}"
          ;;
        complete)
          echo ""
          AVG=$(echo "$DATA" | jq -r '.avg_score' 2>/dev/null || echo "?")
          PASSED=$(echo "$DATA" | jq -r '.passed' 2>/dev/null || echo "false")
          echo "  avg_score=${AVG} passed=${PASSED}"
          ;;
        error|case_error)
          MSG=$(echo "$DATA" | jq -r '.message' 2>/dev/null || echo "unknown error")
          warn "  Error: ${MSG}"
          ;;
      esac
    done

# ── Step 7: Check pass/fail and promote ───────────────────────────────────────
info "Step 7/7 — Checking gate result"
GATE=$(curl -sf \
  -H "X-Eval-Key: ${EVAL_API_KEY}" \
  "${CANARY_HOST}/api/v1/eval/runs/${RUN_ID}/pass-fail")

PASSED=$(echo "${GATE}" | jq -r '.passed')
AVG=$(echo "${GATE}" | jq -r '.avg_score')
STATUS=$(echo "${GATE}" | jq -r '.status')

echo ""
echo "────────────────────────────────────────"
echo "  Eval run status : ${STATUS}"
echo "  Average score   : ${AVG} / 10"
echo "  Threshold       : ${THRESHOLD}"
echo "  Gate result     : ${PASSED}"
echo "────────────────────────────────────────"

if [ "${PASSED}" = "true" ]; then
  info "PASS — avg score ${AVG} >= threshold ${THRESHOLD}"
  if [ "${SKIP_PROD}" = "1" ]; then
    warn "SKIP_PROD=1 — skipping production deploy."
  else
    info "Promoting to production: ${PROD_APP}"
    fly deploy --config fly-single.toml --app "${PROD_APP}"
    info "Production deploy complete."
  fi
else
  err "FAIL — avg score ${AVG} < threshold ${THRESHOLD}"
  err "Production was NOT updated."
  exit 1
fi
