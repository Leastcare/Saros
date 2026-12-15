#!/bin/bash
# SAROS ECLIPSE launcher. Usage: dashboard/run.sh [--build] [--dev]
#   default : serve the built UI + API on http://127.0.0.1:8765 (read-only adapter; writes only dashboard/var/)
#   --build : (re)build the frontend first        --dev : API on :8765 + Vite dev server on :5173
set -eu
D=$(cd "$(dirname "$0")" && pwd)
export PATH=~/.local/node/bin:$PATH
PY=${DASH_PY:-~/dash-venv/bin/python}
[ -x "$PY" ] || { echo "missing $PY: python3 -m venv ~/dash-venv && ~/dash-venv/bin/pip install -r $D/backend/requirements.txt"; exit 1; }
if [ "${1:-}" = "--build" ] || [ ! -f "$D/frontend/dist/index.html" ]; then
  ( cd "$D/frontend" && { [ -d node_modules ] || npm ci --no-fund --no-audit; } && npm run build )
fi
if [ "${1:-}" = "--dev" ]; then
  "$PY" -m uvicorn saros_dash.app:app --app-dir "$D/backend" --host 127.0.0.1 --port 8765 &
  trap 'kill %1' EXIT
  cd "$D/frontend" && npx vite
else
  echo "SAROS ECLIPSE on http://127.0.0.1:8765"
  exec "$PY" -m uvicorn saros_dash.app:app --app-dir "$D/backend" --host 127.0.0.1 --port 8765 --log-level warning
fi
