# SkillOpt Experiment Data

Packaged at: 2026-07-13T05:09:09.129183+00:00

## Contents

- `episodes/` — exported agent runs from `kinsight_tmp.agno_traces/spans`
- `templates/` — task/agent/skill definitions (20 tasks, train/val/test)
- `skills_v0/` — initial skill markdown (intentionally flawed for optimization)
- `bootstrap/` — agent/skill/schedule IDs from bootstrap
- `verifiers/` — scoring rubrics for validation gate

## Stats

- Episodes: 220
- Splits: {"train": 88, "val": 88, "test": 44}
- Tasks: {"T01": 11, "T02": 11, "T03": 11, "T04": 11, "T05": 11, "T06": 11, "T07": 11, "T08": 11, "T09": 11, "T10": 11, "T11": 11, "T12": 11, "T13": 11, "T14": 11, "T15": 11, "T16": 11, "T17": 11, "T18": 11, "T19": 11, "T20": 11}

## Usage with SkillOpt-Sleep

1. Use `episodes/train.jsonl` for mining/replay
2. Use `episodes/val.jsonl` for held-out gate
3. Use `episodes/test.jsonl` for final evaluation
4. Propose edits to `skills_v0/*/SKILL.md`, score with `verifiers/catalog.json`
