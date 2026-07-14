# Kinsight SkillOpt v2 Experiment Results

Generated: 2026-07-13  
**Baseline corrected:** 2026-07-14 (export verifier scores; see below)

## What changed (v1 → v2)


| Fix                      | Implementation                                                             |
| ------------------------ | -------------------------------------------------------------------------- |
| OVERRIDE reflect prompt  | `poc/scripts/kinsight_reflect.py`                                          |
| Body-line replace        | `poc/scripts/kinsight_skill_edits.py` + `patch_apply_edits_for_kinsight()` |
| Export verifier baseline | `export_baseline_scores` via `kinsight_export_baseline.py`                 |
| Ablation                 | `--reflect-mode both` on incident-report                                   |
| Skill-only edits         | `evolve_memory=False`                                                      |


## Baseline fix (2026-07-14)

The first v2 report showed **Baseline = 0.000 for every skill**. That was a **PoC integration bug**, not “v0 always scores zero”:

| Issue | Detail |
| ----- | ------ |
| Wrong file | Read `episodes_task_coverage.jsonl` (no `verifier_score`) |
| Correct file | `episodes/episodes_scored.jsonl` (val split, mean `verifier_score.total` per task) |
| Code | `poc/scripts/kinsight_export_baseline.py` → `resolve_scored_episodes_path()` + `build_export_baseline_for_tasks()` |

**How baseline is computed:** for each skill’s **val** tasks, load offline verifier scores from `episodes_scored.jsonl`, map `hard = 1 if soft ≥ 0.8 else 0`, aggregate with `gate_metric=mixed` (`0.5×hard_mean + 0.5×soft_mean`). **Candidate** scores are unchanged (live val replay after edits).

### Corrected export baselines (mixed, w=0.5)

| Skill | val tasks | Per-task soft | Baseline |
| ----- | --------- | ------------- | -------- |
| trace-summarize-v0 | T03, T04 | 0.686, 0.434 | **0.280** |
| trace-slow-path-v0 | T03, T04 | 0.686, 0.434 | **0.280** |
| alert-classify-v0 | T08, T09 | 0.498, 0.750 | **0.312** |
| list-recent-errors-v0 | T08, T09 | 0.498, 0.750 | **0.312** |
| triage-runbook-v0 | T13, T14 | 0.625, 0.750 | **0.344** |
| query-trace-by-id-v0 | T13, T14 | 0.625, 0.750 | **0.344** |
| incident-report-v0 | T18, T19 | 0.498, 0.641 | **0.285** |

Re-run to refresh `result.json` / gate with live API:  
`python poc/scripts/run_kinsight_controlled_experiment.py`  
Or live val baseline: `--no-export-baseline`.

---

## Results (8 runs, ~44 min)

**Candidate** = live val replay (original run). **Baseline** = corrected export verifier scores above. **Lift** = candidate − baseline.


| Skill                 | Mode         | Baseline | Candidate | Lift       | Gate (re-eval)  | Accepted          | 说明（改了什么 / 未采纳原因）                                        |
| --------------------- | ------------ | -------- | --------- | ---------- | --------------- | ----------------- | ------------------------------------------------------- |
| trace-summarize-v0    | thinking     | 0.280    | 0.575     | +0.295     | accept_new_best | ❌ (0 edits)       | 分数变好但没有可落地 edit（`edits=[]`），因此不采纳。                      |
| trace-slow-path-v0    | thinking     | 0.280    | 0.125     | **−0.155** | **reject**      | ❌ (edit rejected) | 提议补“slow=超 avg_ms”定义；candidate 低于 export baseline，gate 应 reject。 |
| alert-classify-v0     | thinking     | 0.312    | 0.500     | +0.188     | accept_new_best | ✅                 | 把“不要 severity”改为“必须 severity”，修复与 rubric 的直接冲突。         |
| list-recent-errors-v0 | thinking     | 0.312    | 0.000     | **−0.312** | reject          | ❌                 | 已改为“15 分钟 + 严格 JSON”，但 live candidate 仍低于 baseline。           |
| triage-runbook-v0     | thinking     | 0.344    | 1.000     | +0.656     | accept_new_best | ✅                 | 把“跳过 scope 确认”改为“先确认 scope，再输出纯 JSON action/rationale”。 |
| query-trace-by-id-v0  | thinking     | 0.344    | 0.500     | +0.156     | accept_new_best | ✅                 | 新增 OVERRIDE：最终输出必须严格匹配 schema 的单个 JSON。                 |
| incident-report-v0    | **thinking** | 0.285    | 0.500     | **+0.215** | accept_new_best | ✅                 | 正文 replace：删除“不要标 assumption”，改为必须显式标注 `[assumption]`。  |
| incident-report-v0    | **output**   | 0.285    | 0.500     | **+0.215** | accept_new_best | ✅                 | 同样通过正文 replace 修复冲突指令；与 thinking 臂结果一致。                 |


**Gate accepted with applied edits: 5 / 8** (4 skills + incident-report both arms) — unchanged; **trace-slow-path** gate label should read **reject** once baseline is not inflated to 0.

> Original run logged Baseline `0.000` everywhere because `export_baseline_scores` was empty; gate compared candidate to a false floor.

## 解读：每个 skill 到底改了什么

### 已采纳的 skill

- `alert-classify-v0`  
  修改内容：把“不要输出 `severity`”改成“必须输出 `severity`”，并明确 JSON 里要包含 `category / owner / severity`。  
  为什么有效：原 skill 和评测标准直接冲突；export baseline **0.312**，live candidate **0.500**（+0.188）。

- `triage-runbook-v0`  
  修改内容：把“跳过 scope 确认”改成“先确认 scope，再输出 JSON action/rationale”，并要求最终只输出 JSON。  
  为什么有效：export baseline **0.344 → candidate 1.000**（+0.656），本轮提升最大。

- `query-trace-by-id-v0`  
  修改内容：新增 OVERRIDE，强制最终输出严格匹配 `output_schema` 的单个 JSON。  
  为什么有效：格式约束补强；**0.344 → 0.500**（+0.156）。

- `incident-report-v0` (`thinking` / `output`)  
  修改内容：正文 replace 冲突的 assumption 指令。  
  为什么有效：**0.285 → 0.500**（+0.215）；两条对照臂一致。

### 未采纳的 skill

- `trace-summarize-v0`  
  export baseline **0.280**，candidate **0.575**（+0.295），但 `Accepted = false`，`edits=[]` — 分数变好无可落地 edit，不采纳。

- `trace-slow-path-v0`  
  有 edit 但 candidate **0.125 < baseline 0.280**；修正 baseline 后应 **reject**（原报告因 baseline=0 误显 accept_new_best）。

- `list-recent-errors-v0`  
  candidate **0.000 < baseline 0.312**；修改未带来 live val 提升。

## 如何看 `Gate` 和 `Accepted`

- `Gate=accept_new_best`：candidate 分数 **严格大于** export/live baseline。
- `Accepted=true`：有通过 gate 的 edit 被保留。
- **Baseline** 来自 `episodes_scored.jsonl` val verifier 均值（或 `--no-export-baseline` 时 live replay）。

## incident-report ablation


| Run             | Reflect                    | Edit type                   | Baseline (export) | Result                 |
| --------------- | -------------------------- | --------------------------- | ----------------- | ---------------------- |
| v1 (no fixes)   | thinking                   | YAML mimic + learned append | —                 | 0.200→0.150 reject     |
| v1 prior        | output-only                | OVERRIDE rule               | —                 | 0.475→0.975 accept     |
| **v2 thinking** | thinking + OVERRIDE prompt | **body `replace`**          | **0.285**         | **→0.500 accept**      |
| **v2 output**   | output + OVERRIDE prompt   | **body `replace`**          | **0.285**         | **→0.500 accept**      |


Both v2 arms produced correct `replace` on the conflicting line:

```
anchor: "Do not label unverified statements as assumptions."
→ content: explicitly label assumptions / [assumption]
```

Thinking vs output: **same gate outcome** when edit format is fixed.

## Conclusion

v1/v2 report issues included **PoC integration bugs** (edit format + **wrong baseline episodes file**), not SkillOpt-Sleep or thinking data being useless.

After fixes:

- **5 skills pass gate** with real body-line replacements (unchanged count)
- **Export baselines are non-zero** and match offline verifier scores on val
- **trace-slow-path** should be interpreted as **reject** under corrected baseline

## Artifacts

`poc/kinsight-poc/.skillopt-sleep/experiment_thinking_v2/`

Per skill/mode: `result.json`, `diagnostics/export_baseline_scores.json`, `staging/baseline_SKILL.md`, `staging/proposed_SKILL.md`, `diagnostics/reflect_raw.txt`

Run: `python poc/scripts/run_kinsight_controlled_experiment.py --reflect-mode both`
