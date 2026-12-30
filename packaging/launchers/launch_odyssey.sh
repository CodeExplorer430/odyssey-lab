#!/usr/bin/env bash
set -euo pipefail
REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$REPO_ROOT"

if [ -x "$REPO_ROOT/.venv/bin/odyssey-lab" ]; then
  exec "$REPO_ROOT/.venv/bin/odyssey-lab" "$@"
elif command -v uv >/dev/null 2>&1; then
  exec uv run --no-sync odyssey-lab "$@"
else
  exec python3 -m odyssey "$@"
fi
