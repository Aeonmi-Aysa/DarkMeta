#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT_DIR"
mkdir -p logs

while true; do
  echo "[$(date -Iseconds)] starting darkmeta bot" >> logs/supervisor.log
  python3.11 scripts/build_prompt_assets.py >> logs/supervisor.log 2>&1 || true
  set +e
  python3.11 -m bot.main >> logs/supervisor.log 2>&1
  exit_code=$?
  set -e
  echo "[$(date -Iseconds)] bot exited with code ${exit_code}; restarting in 2s" >> logs/supervisor.log
  sleep 2
done
