#!/usr/bin/env bash
# Wait for Postgres to be available
set -e
host=${1:-localhost}
port=${2:-5432}
user=${3:-postgres}
echo "Waiting for postgres at $host:$port..."
until pg_isready -h "$host" -p "$port" -U "$user" >/dev/null 2>&1; do
  sleep 1
done
echo "Postgres is available"
