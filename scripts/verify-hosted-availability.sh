#!/usr/bin/env bash
# Checks that a Nexus Career environment is up. Every number printed here is
# measured; anything that cannot be checked is reported as skipped or failed.
#
# Local (Docker Compose):  bash scripts/verify-hosted-availability.sh
# Hosted (e.g. Vercel):    BACKEND_URL=https://<api domain> FRONTEND_URL=https://<frontend domain> \
#                          bash scripts/verify-hosted-availability.sh
set -euo pipefail

BACKEND_URL="${BACKEND_URL:-http://localhost:8000}"
FRONTEND_URL="${FRONTEND_URL:-http://localhost:5173}"
BACKEND_URL="${BACKEND_URL%/}"
FRONTEND_URL="${FRONTEND_URL%/}"

# Row counts come straight from the database, which is only reachable for the
# local Compose stack. Set CHECK_LOCAL_DB=0 to skip it, or 1 to force it.
case "$BACKEND_URL" in
  http://localhost*|http://127.0.0.1*) CHECK_LOCAL_DB="${CHECK_LOCAL_DB:-1}" ;;
  *) CHECK_LOCAL_DB="${CHECK_LOCAL_DB:-0}" ;;
esac

fail() { echo "  FAILED: $*" >&2; exit 1; }

echo "=================================================================="
echo " Nexus Career - Environment Availability Check"
echo " Backend:  ${BACKEND_URL}"
echo " Frontend: ${FRONTEND_URL}"
echo "=================================================================="

echo "[1/5] Backend health (${BACKEND_URL}/api/v1/health/), 5 probes..."
for i in 1 2 3 4 5; do
  RESULT=$(curl -s -o /dev/null -w "%{http_code} %{time_total}" "${BACKEND_URL}/api/v1/health/" || true)
  CODE="${RESULT%% *}"
  echo "  Probe #$i: HTTP ${CODE} (${RESULT#* }s)"
  [ "$CODE" = "200" ] || fail "health check returned HTTP ${CODE}"
done

echo "[2/5] Frontend (${FRONTEND_URL}/ and a client-side route)..."
for path in "/" "/login"; do
  CODE=$(curl -s -o /dev/null -w "%{http_code}" "${FRONTEND_URL}${path}" || true)
  echo "  ${path}: HTTP ${CODE}"
  [ "$CODE" = "200" ] || fail "frontend ${path} returned HTTP ${CODE}"
done

echo "[3/5] Public API and schema..."
OPPS_BODY=$(curl -s -w "\n%{http_code}" "${BACKEND_URL}/api/v1/opportunities/" || true)
API_CODE="${OPPS_BODY##*$'\n'}"
OPPS_COUNT=$(printf '%s' "$OPPS_BODY" | grep -o '"count":[0-9]*' | head -1 | cut -d: -f2 || true)
SCHEMA_CODE=$(curl -s -o /dev/null -w "%{http_code}" "${BACKEND_URL}/api/schema/" || true)
echo "  Opportunities API: HTTP ${API_CODE} (published opportunities reported by the API: ${OPPS_COUNT:-unknown})"
echo "  OpenAPI schema:    HTTP ${SCHEMA_CODE}"
[ "$API_CODE" = "200" ] || fail "opportunities API returned HTTP ${API_CODE}"
[ "$SCHEMA_CODE" = "200" ] || fail "schema returned HTTP ${SCHEMA_CODE}"

echo "[4/5] Database row counts..."
if [ "$CHECK_LOCAL_DB" = "1" ]; then
  DB_USER="${POSTGRES_USER:-nexus_user}"
  DB_NAME="${POSTGRES_DB:-nexus_career}"
  USERS=$(docker compose exec -T db psql -U "$DB_USER" -d "$DB_NAME" -tAc "SELECT count(*) FROM users;") \
    || fail "could not query the local database container"
  OPPS=$(docker compose exec -T db psql -U "$DB_USER" -d "$DB_NAME" -tAc "SELECT count(*) FROM opportunities;") \
    || fail "could not query the local database container"
  echo "  users: ${USERS}, opportunities: ${OPPS}"
else
  echo "  Skipped: the database is not the local Compose container."
fi

echo "[5/5] Security headers on the API..."
HEADERS=$(curl -sI "${BACKEND_URL}/api/v1/health/" || true)
for header in "x-content-type-options" "x-frame-options" "referrer-policy"; do
  LINE=$(printf '%s\n' "$HEADERS" | grep -i "^${header}:" || true)
  [ -n "$LINE" ] || fail "missing ${header} header"
  echo "  ${LINE%$'\r'}"
done

echo "=================================================================="
echo " SUCCESS: all checks above passed"
echo "=================================================================="
