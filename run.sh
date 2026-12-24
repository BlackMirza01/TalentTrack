#!/usr/bin/env bash
# Start API :8104 and UI :5204
set -euo pipefail
ROOT="$(cd "$(dirname "$0")" && pwd)"
cd "$ROOT"

if [[ ! -d .venv ]]; then
  python3 -m venv .venv
fi
# shellcheck disable=SC1091
source .venv/bin/activate
pip install -q -r requirements.txt

mkdir -p data outbox uploads

export PYTHONPATH="$ROOT/backend:${PYTHONPATH:-}"

# kill previous listeners if any (dev convenience)
for port in 8104 5204; do
  if command -v fuser >/dev/null 2>&1; then
    fuser -k "${port}/tcp" 2>/dev/null || true
  fi
done

uvicorn app.main:app --app-dir "$ROOT/backend" --host 127.0.0.1 --port 8104 --reload &
API_PID=$!

cd "$ROOT/frontend"
if [[ ! -d node_modules ]]; then
  npm install
fi
npm run dev &
UI_PID=$!

cleanup() {
  kill "$API_PID" "$UI_PID" 2>/dev/null || true
}
trap cleanup EXIT

echo "TalentTrack API http://127.0.0.1:8104"
echo "TalentTrack UI  http://127.0.0.1:5204"
echo "Login: recruiter@talent.local / password123"
wait
