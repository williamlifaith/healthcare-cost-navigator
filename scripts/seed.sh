#!/usr/bin/env bash
set -euo pipefail
# Usage: ./scripts/seed.sh --prices ../MUP_INP_RY24_P03_V10_DY22_PrvSvc.csv [--zip-latlon path/to/zip.csv] [--limit 500]

PRICES=""
ZIP_LATLON=""
LIMIT=""

while [[ $# -gt 0 ]]; do
  case $1 in
    --prices) PRICES="$2"; shift 2;;
    --zip-latlon) ZIP_LATLON="$2"; shift 2;;
    --limit) LIMIT="$2"; shift 2;;
    *) echo "Unknown arg $1"; exit 1;;
  esac
done

if [[ -z "$PRICES" ]]; then
  echo "--prices is required"; exit 1
fi

echo "Seeding DB with prices: $PRICES"

# If docker is available and compose project is running, run inside api container
if command -v docker >/dev/null 2>&1; then
  if docker compose -p hcnav ps | grep -q api; then
    echo "Running ETL inside api container"
    CMD="python -m app.etl --prices /data/prices.csv"
    if [[ -n "$ZIP_LATLON" ]]; then
      CMD="$CMD --zip-latlon /data/zip.csv"
    fi
    if [[ -n "$LIMIT" ]]; then
      CMD="$CMD --limit $LIMIT"
    fi
    # Ensure target dir exists in container before docker cp (avoids tar/closed pipe errors)
    docker compose -p hcnav exec api sh -c "mkdir -p /data"
    docker cp "$PRICES" "$(docker compose -p hcnav ps -q api)":/data/prices.csv
    if [[ -n "$ZIP_LATLON" ]]; then
      docker cp "$ZIP_LATLON" "$(docker compose -p hcnav ps -q api)":/data/zip.csv
    fi
  # Run from container root and set PYTHONPATH=/ so Python can import the 'app' package located at /app
  docker compose -p hcnav exec -w / api sh -c "PYTHONPATH=/ $CMD"
    exit 0
  fi
fi

# Fall back to running in local venv
if [[ -f .venv/bin/python ]]; then
  PY=.venv/bin/python
else
  PY=python
fi

CMD="$PY -m app.etl --prices $PRICES"
if [[ -n "$ZIP_LATLON" ]]; then
  CMD="$CMD --zip-latlon $ZIP_LATLON"
fi
if [[ -n "$LIMIT" ]]; then
  CMD="$CMD --limit $LIMIT"
fi

echo "Running: $CMD"
eval $CMD
