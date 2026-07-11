#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
PY="${ROOT}/.venv/bin/python"
if [[ ! -x "$PY" ]]; then PY="python3"; fi
cd "$ROOT/scripts"
"$PY" convert_fable_traces.py --limit "${LIMIT:-40}"
"$PY" run_sleep_poc.py --mode mock --dry-run "$@"
"$PY" run_sleep_poc.py --mode mock "$@"
