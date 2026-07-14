#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
PY="${ROOT}/.venv/bin/python"
if [[ ! -x "$PY" ]]; then PY="python3"; fi

SKILL="${SKILL:-skillopt-incident-report-v0}"
DATA_DIR="${KINSIGHT_EXPERIMENT_DATA:-/Users/ksc/Desktop/workstation/kinsight/skill-opt/experiment_data}"

cd "$ROOT/scripts"
echo "==> Converting tasks from $DATA_DIR (skill=$SKILL)"
"$PY" convert_kinsight_tasks.py --data-dir "$DATA_DIR" --skill "$SKILL"

echo "==> Dry-run (mock)"
"$PY" run_kinsight_sleep.py --data-dir "$DATA_DIR" --skill "$SKILL" --mode mock --dry-run --json

echo "==> Full mock cycle"
"$PY" run_kinsight_sleep.py --data-dir "$DATA_DIR" --skill "$SKILL" --mode mock --json "$@"
