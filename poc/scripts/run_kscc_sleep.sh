#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
PY="${ROOT}/.venv/bin/python"
if [[ ! -x "$PY" ]]; then PY="python3"; fi
cd "$ROOT/scripts"
if [[ ! -x "${ROOT}/.venv/bin/python" ]]; then
  python3 -m venv "${ROOT}/.venv"
  "${ROOT}/.venv/bin/pip" install -q openai
fi
"$PY" convert_fable_traces.py --limit "${LIMIT:-20}"
"$PY" test_kscc_api.py
"$PY" run_sleep_poc.py --mode kscc --max-tasks "${MAX_TASKS:-10}" "$@"
