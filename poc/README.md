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

## Layout

- `fable-poc/SKILL.md` — seed skill evolved by Sleep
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
