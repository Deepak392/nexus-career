#!/usr/bin/env bash
set -euo pipefail

mode="${1:-}"
case "$mode" in
  --staging)
    : "${BACKEND_URL:?Set BACKEND_URL to the staging API HTTPS origin}"
    : "${FRONTEND_URL:?Set FRONTEND_URL to the staging frontend HTTPS origin}"
    ;;
  "")
    BACKEND_URL="${BACKEND_URL:-http://localhost:8000}"
    FRONTEND_URL="${FRONTEND_URL:-http://localhost:5173}"
    ;;
  *) echo "Usage: $0 [--staging]" >&2; exit 2 ;;
esac

BACKEND_URL="${BACKEND_URL%/}"
FRONTEND_URL="${FRONTEND_URL%/}"
if [[ "$mode" == --staging ]]; then
  https_origin='^https://[a-zA-Z0-9.-]+(:[0-9]+)?$'
  if [[ ! "$BACKEND_URL" =~ $https_origin || ! "$FRONTEND_URL" =~ $https_origin || "${BACKEND_URL,,}" == "${FRONTEND_URL,,}" ]]; then
    echo 'Use distinct HTTPS origins for the staging frontend and API, without paths.' >&2
    exit 2
  fi
fi

http() {
  curl --silent --show-error --connect-timeout 10 --max-time 30 "$@"
}

require_200() {
  local url="$1" result
  result=$(http -o /dev/null -w '%{http_code} (%{time_total}s)' "$url")
  echo "  $url — HTTP $result"
  [[ "$result" == '200 '* ]]
}

read_header() {
  local name="$1"
  awk -v name="$name" 'tolower($0) ~ ("^" name ":[[:space:]]*") {
    sub(/^[^:]+:[[:space:]]*/, ""); sub(/[[:space:]]+$/, ""); print
  }'
}

echo "=================================================================="
echo " Nexus Career — Hosted Environment Availability Check (Sprint 4)"
echo "=================================================================="

echo '[1/5] Checking API health and response times...'
for i in {1..5}; do
  require_200 "${BACKEND_URL}/api/v1/health/"
done

echo '[2/5] Checking the frontend and a direct sign-in route...'
require_200 "${FRONTEND_URL}/"
require_200 "${FRONTEND_URL}/login/student"

echo '[3/5] Checking the database-backed opportunities API and OpenAPI schema...'
require_200 "${BACKEND_URL}/api/v1/opportunities/"
require_200 "${BACKEND_URL}/api/schema/"

echo '[4/5] Checking permission for browser requests from the frontend origin...'
cors=$(http -f -D - -o /dev/null -X OPTIONS \
  -H "Origin: ${FRONTEND_URL}" \
  -H 'Access-Control-Request-Method: POST' \
  -H 'Access-Control-Request-Headers: authorization, content-type' \
  "${BACKEND_URL}/api/v1/auth/logout/")
allowed_origin=$(read_header access-control-allow-origin <<< "$cors")
allowed_headers=$(read_header access-control-allow-headers <<< "$cors")
allowed_methods=$(read_header access-control-allow-methods <<< "$cors")
allowed_headers="${allowed_headers,,}"
allowed_methods="${allowed_methods^^}"
if [[ "$allowed_origin" != "$FRONTEND_URL" ]] \
  || [[ ",${allowed_headers//[[:space:]]/}," != *,authorization,* ]] \
  || [[ ",${allowed_headers//[[:space:]]/}," != *,content-type,* ]] \
  || [[ ",${allowed_methods//[[:space:]]/}," != *,POST,* ]]; then
  echo 'The API did not allow the frontend origin and the headers needed for authenticated writes.' >&2
  exit 1
fi

echo '[5/5] Checking API response headers...'
headers=$(http -f -D - -o /dev/null "${BACKEND_URL}/api/v1/health/")
[[ "$(read_header x-content-type-options <<< "$headers")" == nosniff ]]
[[ "$(read_header x-frame-options <<< "$headers")" == DENY ]]

echo "=================================================================="
echo " SUCCESS: Availability checks passed"
echo "=================================================================="
