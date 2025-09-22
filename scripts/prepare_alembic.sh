#!/usr/bin/env bash
set -euo pipefail
echo "This script creates a placeholder alembic directory and shows commands to init alembic."
mkdir -p alembic/versions
cat > alembic/env.py <<'PY'
# Alembic env.py placeholder - please run `alembic init alembic` locally to generate a proper config
print('Run: alembic init alembic')
PY
echo "Created placeholder alembic/ directory. Run 'alembic init alembic' locally to finish setup."
