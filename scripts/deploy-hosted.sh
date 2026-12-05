#!/usr/bin/env bash
# Two modes:
# 1. Hosted (Vercel + hosted PostgreSQL): set HOSTED_PGHOST and friends. This
#    applies migrations to the hosted database from your machine. Vercel itself
#    builds and deploys the code from GitHub. Demo data is never seeded here:
#    the demo accounts include a superuser whose password is public.
# 2. Local Docker Compose stack: no HOSTED_PGHOST.
set -euo pipefail

echo "=================================================================="
echo " Nexus Career - Deployment and Update"
echo "=================================================================="

# Compose reads .env to fill in required values such as POSTGRES_PASSWORD,
# even when it only runs a one-off backend container.
if [ ! -f .env ]; then
  cp .env.example .env
  echo "[Config] Created .env from .env.example"
fi

if [ -n "${HOSTED_PGHOST:-}" ]; then
  echo "[Hosted] Applying migrations to hosted PostgreSQL (${HOSTED_PGHOST})..."
  docker compose run --rm --no-deps -T \
    -e PGHOST="$HOSTED_PGHOST" \
    -e PGPORT="${HOSTED_PGPORT:-5432}" \
    -e PGUSER="${HOSTED_PGUSER:?Set HOSTED_PGUSER}" \
    -e PGPASSWORD="${HOSTED_PGPASSWORD:?Set HOSTED_PGPASSWORD}" \
    -e PGDATABASE="${HOSTED_PGDATABASE:-nexus_career}" \
    -e PGSSLMODE="${HOSTED_PGSSLMODE:-require}" \
    backend sh -c "python manage.py migrate --noinput && python manage.py check"

  if [ -n "${BACKEND_URL:-}" ] && [ -n "${FRONTEND_URL:-}" ]; then
    bash scripts/verify-hosted-availability.sh
  else
    echo "[Verify] Skipped. Set BACKEND_URL and FRONTEND_URL to the hosted addresses to check them."
  fi
else
  echo "[Deploy] Building and starting db, backend and frontend..."
  # The backend container applies migrations and seeds local demo data on start.
  docker compose up -d --build --wait --remove-orphans

  echo "[Check] Running Django system checks..."
  docker compose exec -T backend python manage.py check

  bash scripts/verify-hosted-availability.sh
fi
