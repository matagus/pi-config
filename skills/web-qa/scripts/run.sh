#!/bin/bash
set -euo pipefail
DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PY="$DIR/.venv/bin/python"
if [[ ! -x "$PY" ]]; then
  echo "Missing runtime. Run: python3 -m venv '$DIR/.venv' && '$PY' -m pip install requests beautifulsoup4 Pillow playwright && '$PY' -m playwright install chromium" >&2
  exit 2
fi
exec "$PY" "$DIR/scripts/qa.py" "$@"