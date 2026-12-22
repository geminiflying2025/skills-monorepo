#!/usr/bin/env bash

set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
LOG_ROOT="$HOME/Library/Logs/Hibor"
mkdir -p "$LOG_ROOT"
LOG_DATE="$(TZ=Asia/Shanghai date +%F)"
PYTHON_APP="$(python3 -c 'import sys; from pathlib import Path; print(Path(sys.base_prefix) / "Resources/Python.app/Contents/MacOS/Python")')"
if [[ ! -x "$PYTHON_APP" ]]; then
  printf 'Python.app not found in the default python3 runtime: %s\n' "$PYTHON_APP" >&2
  exit 1
fi
exec "$PYTHON_APP" -u "$ROOT_DIR/scripts/hibor_daily_job.py" "$@" >>"$LOG_ROOT/daily-$LOG_DATE.log" 2>&1
