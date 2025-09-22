#!/usr/bin/env bash
set -euo pipefail
HOST=${DB_HOST:-db}
PORT=${DB_PORT:-5432}

echo "Waiting for database $HOST:$PORT..."
until pg_isready -h "$HOST" -p "$PORT" -U "${DB_USER:-postgres}" >/dev/null 2>&1; do
  sleep 1
done
echo "Database is ready, starting uvicorn"

# Ensure the container root is on PYTHONPATH so `import app` works even when
# uvicorn is invoked from the entrypoint. This mirrors how we run commands
# during development (PYTHONPATH=/ ...).
export PYTHONPATH=${PYTHONPATH:-/}

exec uvicorn app.main:app --host 0.0.0.0 --port 8000
