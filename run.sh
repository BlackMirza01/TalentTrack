#!/usr/bin/env bash
# Start API :8104 and UI :5204
set -euo pipefail
# "pwd -W" gives a native path under Git Bash on Windows
ROOT="$(cd "$(dirname "$0")" && (pwd -W 2>/dev/null || pwd))"
PYTHON=python3
"$PYTHON" -c "" 2>/dev/null || PYTHON=python
cd "$ROOT"

if [[ ! -d .venv ]]; then
  "$PYTHON" -m venv .venv
fi
# virtualenvs keep their programs in Scripts/ on Windows and bin/ elsewhere
VENV_BIN=.venv/bin
[[ -d .venv/Scripts ]] && VENV_BIN=.venv/Scripts
# shellcheck disable=SC1091
source "$VENV_BIN/activate"
python -m pip install -q -r requirements.txt

mkdir -p data outbox uploads

if [[ ! -f .env ]]; then
  {
    printf 'TALENT_SECRET_KEY=%s\n' "$("$PYTHON" -c 'import secrets; print(secrets.token_urlsafe(48))')"
    printf 'TALENT_DEMO_PASSWORD=%s\n' "$("$PYTHON" -c 'import secrets; print(secrets.token_urlsafe(12))')"
    printf 'TALENT_SEED_DEMO_DATA=true\n'
  } > .env
fi

export PYTHONPATH="$ROOT/backend"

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
echo "Demo users: recruiter@, hm@, admin@talent.local — password is TALENT_DEMO_PASSWORD in .env"
wait
