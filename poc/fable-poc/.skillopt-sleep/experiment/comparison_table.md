# SkillOpt-Sleep 对照实验结果汇总

生成时间：2026-07-11 19:50

实验条件：seed=42，holdout=0.34，40 tasks（26 train + 14 val），无 max-tasks 截断。

## 表 1 — 全部 Arm 一览

| Arm | 标签 | 起点 | Backend | Gate | Baseline | Candidate | Lift | Adopt | 耗时 | Tokens |
|-----|------|------|---------|------|----------|-----------|------|-------|------|--------|
| R1 | mock-seed-v0 | seed | mock | on | 0.375 | 0.857 | +0.482 | ✅ | instant | 0 |
| R2 | mock-on-r1 | R1 | mock | on | 0.857 | 0.857 | +0.000 | ❌ reject | instant | 0 |
| R3 | llm-seed-v0 | seed | kingsoft | on | 0.025 | 0.389 | +0.364 | ✅ | 38.4m | 360,607 |
| R4 | llm-on-r3 | R3 | kingsoft | on | 0.057 | 0.396 | +0.339 | ✅ | 26.7m | 392,942 |
| R5 | llm-seed-no-adopt | seed | kingsoft | on | 0.046 | 0.357 | +0.311 | ❌ | 27.8m | 345,780 |
| R6 | llm-gate-off | seed | kingsoft | off | 0.000 | 0.000 | +0.000 | ❌ | 18.6m | 215,271 |
| R7 | llm-on-r4 | R4 | kingsoft | on | 0.229 | 0.296 | +0.068 | ✅ | 17.7m | 269,597 |
| R8 | eval-seed-baseline | seed | kingsoft | — | — | **0.032** (eval) | — | n/a | — | — |

## 表 2 — Mock 演进线（tasks_mock，rule 评分）

| 步骤 | Arm | 开始时 baseline | 提案 candidate | Lift | 结果 |
|------|-----|-----------------|----------------|------|------|
| R1 | mock-seed-v0 | 0.375 | 0.857 | +0.482 | adopt ✅ |
| R2 | mock-on-r1 | 0.857 | 0.857 | +0.000 | reject / 无提升 |

**Mock 结论：** R1 seed→v1 提升 +0.48（0.375→0.857）；R2 已达 ceiling，gate reject。

## 表 3 — LLM 演进线（tasks_real，rubric 评分）

| 步骤 | Arm | 开始时 baseline | 提案 candidate | Lift | Adopt |
|------|-----|-----------------|----------------|------|-------|
| R3 | llm-seed-v0 | 0.025 | 0.389 | +0.364 | ✅ |
| R4 | llm-on-r3 | 0.057 | 0.396 | +0.339 | ✅ |
| R7 | llm-on-r4 | 0.229 | 0.296 | +0.068 | ✅ |

**LLM 主线结论：**
- R3（seed→v1）：+0.36，最大单跳提升
- R4（v1→v2）：+0.34，继续提升
- R7（v2→v3）：+0.07，收益递减

## 表 4 — 对照组 & 基线

| Arm | 设计目的 | Baseline | Candidate | Lift | Gate | Live 是否变化 |
|-----|----------|----------|-----------|------|------|---------------|
| R5 | 不 adopt 对照 | 0.046 | 0.357 | +0.311 | accept_new_best | 否（seed） |
| R6 | gate-off 消融 | 0.000 | 0.000 | +0.000 | greedy_applied | 否（seed） |
| R8 | seed 外部基线 | — | mixed=0.032 | — | eval | 冻结 seed，仅 eval（无 Sleep） |

## 表 5 — 相对 seed 基线（LLM val 分数）

| Skill 版本 | 来源 | val mixed | vs R8 seed |
|------------|------|-----------|------------|
| R8 seed（基线） | seed_SKILL.md | 0.032 | +0.000 |
| R3 candidate（v1 提案） | R3 proposed | 0.389 | +0.357 |
| R4 candidate（v2 提案） | R4 proposed | 0.396 | +0.364 |
| R5 candidate（未 adopt） | R5 proposed | 0.357 | +0.325 |
| R7 candidate（v3 提案） | R7 proposed | 0.296 | +0.264 |

> 注：表 5 的 candidate 分数来自各 arm 的 in-night gate replay（同 arm 内可比）。
> 跨 arm 严格对比需用 `compare_sleep_runs.py --eval` 在同一 frozen val 上重放。

## 核心结论

1. **自升级有效**：Mock R1 +0.48；LLM R3 +0.36（seed baseline 0.025→0.389）。
2. **多跳递减**：R4 仍 +0.34，R7 仅 +0.07，第三轮边际收益很小。
3. **Adopt 必要**：R5 提案 +0.31 但 live 未变，说明 staging≠生效。
4. **Gate 必要**：R6 gate-off 分数 0.0，greedy 无法通过 rubric。
5. **Seed 基线极低**：R8 mixed=0.032（0/14 pass），LLM 优化空间很大。

## 产物路径

- 原始结果：`experiment/results/R*.json`
- Skill 快照：`experiment/snapshots/R*/live_SKILL.md` / `proposed_SKILL.md`
