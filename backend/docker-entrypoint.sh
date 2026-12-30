#!/bin/sh
set -eu

# Ensure SQLite parent directory exists (persistent volume mounted at /app/data)
mkdir -p /app/data

# Apply Alembic migrations safely (idempotent; preserves existing records)
alembic upgrade head
alembic current

WORKERS="${UVICORN_WORKERS:-1}"
exec uvicorn backend.api:app --host 0.0.0.0 --port 8000 --workers "${WORKERS}"
