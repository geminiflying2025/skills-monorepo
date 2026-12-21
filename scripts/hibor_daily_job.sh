#!/usr/bin/env bash

set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
LOG_ROOT="$HOME/Library/Logs/Hibor"
mkdir -p "$LOG_ROOT"
LOG_DATE="$(TZ=Asia/Shanghai date +%F)"
exec python3 -u "$ROOT_DIR/scripts/hibor_daily_job.py" "$@" >>"$LOG_ROOT/daily-$LOG_DATE.log" 2>&1
