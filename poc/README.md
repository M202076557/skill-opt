# Fable → SkillOpt-Sleep PoC

## Quick start (mock, no API key)

```bash
cd poc/scripts
bash run_mock_sleep.sh
```

## Kingsoft OpenAPI（与 mcp-ai-server 相同方式）

配置来源（按优先级）：
1. 环境变量 `KINGSOFT_API_KEY` / `KINGSOFT_BASE_URL` / `KINGSOFT_MODEL`
2. `poc/config/kingsoft.yaml`
3. `mcp-ai-server/configs/config.yaml` 的 `kingsoft` 段

调用方式与 mcp-ai-server 一致：
`POST {base_url}/chat/completions` + `Authorization: Bearer {api_key}`

```bash
cd poc
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python scripts/test_kscc_api.py
.venv/bin/python scripts/run_sleep_poc.py --mode kingsoft --max-tasks 5
```

当前实测：`http://mgw.proxy.ksyun.com/v1` 与 `http://10.69.93.80/v1` 均返回
`403 ClientForbidden`（客户端/API Key 被网关禁用），需联系管理员开通。

## Kinsight experiment_data (offline validation)

Uses packaged Kinsight episodes from `kinsight/skill-opt/experiment_data/` without
writing back to Kinsight.

### Mock (fast pipeline check)

```bash
cd poc/scripts
bash run_kinsight_sleep.sh
```

### Live replay + Kingsoft judge (`--mode kinsight`)

- **Replay**: `POST /api/v1/kinsight-server/agents/{release_id}/runs` on xhh-dev
- **Judge / reflect**: `poc/config/kingsoft.yaml` (deepseek-v4-flash)

```bash
export KINSIGHT_AUTH_TOKEN='<jwt>'
export KINSIGHT_USER_ID='xionghongheng'
cd poc/scripts
../.venv/bin/python3 run_kinsight_sleep.py \
  --skill skillopt-incident-report-v0 --mode kinsight --json
```

Copy `poc/config/kinsight.yaml.example` → `kinsight.yaml` for base URL (token via env).

Outputs: `kinsight-poc/.skillopt-sleep/staging/<timestamp>/`

- `baseline_SKILL.md` — skill before this night's edits (v0 snapshot)
- `proposed_SKILL.md` — gated candidate (v1 proposal)

## Layout

- `fable-poc/SKILL.md` — seed skill evolved by Sleep
- `kinsight-poc/SKILL.md` — Kinsight v0 skill copy for Sleep
- `kinsight-poc/tasks/` — converted TaskRecords from experiment_data
- `fable-poc/tasks/tasks_mock.json` — mock-friendly tasks with `rule:*` tags
- `fable-poc/tasks/tasks_real.json` — rubric tasks for KSCC backend
- `scripts/convert_fable_traces.py` — Fable pi-traces converter
- `scripts/run_sleep_poc.py` — orchestrator

## Outputs

After a successful run (non dry-run), inspect:

```
fable-poc/.skillopt-sleep/staging/<timestamp>/
  proposed_SKILL.md
  report.md
```

Adopt manually from SkillOpt-Sleep CLI or re-run with `--auto-adopt`.

## Compare nights (seed vs skill_v1)

Seed skill (fixed reference): `fable-poc/skills/seed_SKILL.md`

```bash
cd poc
.venv/bin/python scripts/compare_sleep_runs.py
.venv/bin/python scripts/compare_sleep_runs.py --eval --mode kingsoft --max-tasks 14
```

Reports: `fable-poc/.skillopt-sleep/eval/comparison.md` and `comparison.json`

## Controlled experiment (R1–R8)

Plan: `fable-poc/.skillopt-sleep/experiment/plan.yaml`

```bash
cd poc
.venv/bin/python scripts/run_controlled_experiment.py --list
.venv/bin/python scripts/run_controlled_experiment.py --track mock    # R1 → R2
.venv/bin/python scripts/run_controlled_experiment.py --track llm     # R3 → R4 → R7
.venv/bin/python scripts/run_controlled_experiment.py --arm R5 R6 R8  # controls + baseline
.venv/bin/python scripts/run_controlled_experiment.py --all --skip-completed
```

Per-arm results: `fable-poc/.skillopt-sleep/experiment/results/R*.json`
Snapshots: `fable-poc/.skillopt-sleep/experiment/snapshots/R*/`
