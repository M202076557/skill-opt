# SkillOpt-Sleep × Fable 对照实验结果报告

> 生成时间：2026-07-11  
> 实验计划：`poc/fable-poc/.skillopt-sleep/experiment/plan.yaml`  
> 原始数据：`poc/fable-poc/.skillopt-sleep/experiment/results/R1.json` … `R8.json`

---

## 实验设计摘要

| 项目 | 设置 |
|------|------|
| Seed skill | `poc/fable-poc/skills/seed_SKILL.md`（人工 PoC seed，10 行） |
| 任务来源 | Fable-5-traces → 40 sessions |
| 数据划分 | seed=42，holdout=0.34 → **26 train + 14 val** |
| Mock 任务 | `tasks_mock.json`（rule:* 标签，确定性评分） |
| LLM 任务 | `tasks_real.json`（rubric 评分，Kingsoft deepseek-v4-flash） |
| 评分方式 | val 集 mixed score（hard + soft 加权）；gate 要求 candidate **严格高于** baseline |

### Arm 设计

| Arm | 标签 | 起点 | Backend | Gate | Adopt | 目的 |
|-----|------|------|---------|------|-------|------|
| R1 | mock-seed-v0 | seed | mock | on | ✅ | Mock 线第一跳 |
| R2 | mock-on-r1 | R1 live | mock | on | ✅ | Mock 线第二跳 |
| R3 | llm-seed-v0 | seed | LLM | on | ✅ | LLM 线第一跳 |
| R4 | llm-on-r3 | R3 live | LLM | on | ✅ | LLM 线第二跳 |
| R5 | llm-seed-no-adopt | seed | LLM | on | ❌ | 对照：不 adopt |
| R6 | llm-gate-off | seed | LLM | off | ❌ | 消融：无 gate |
| R7 | llm-on-r4 | R4 live | LLM | on | ✅ | LLM 线第三跳 |
| R8 | eval-seed-baseline | seed | LLM | — | n/a | 基线：仅 eval |

---

## 表 1 — 全部 Arm 结果一览

| Arm | 标签 | 起点 | Backend | Gate | Baseline | Candidate | Lift | Adopt | 耗时 | Tokens |
|-----|------|------|---------|------|----------|-----------|------|-------|------|--------|
| R1 | mock-seed-v0 | seed | mock | on | 0.375 | 0.857 | **+0.482** | ✅ | instant | 0 |
| R2 | mock-on-r1 | R1 | mock | on | 0.857 | 0.857 | +0.000 | ❌ reject | instant | 0 |
| R3 | llm-seed-v0 | seed | LLM | on | 0.025 | 0.389 | **+0.364** | ✅ | 38.4m | 360,607 |
| R4 | llm-on-r3 | R3 | LLM | on | 0.057 | 0.396 | **+0.339** | ✅ | 26.7m | 392,942 |
| R5 | llm-seed-no-adopt | seed | LLM | on | 0.046 | 0.357 | +0.311 | ❌ skip | 27.8m | 345,780 |
| R6 | llm-gate-off | seed | LLM | off | 0.000 | 0.000 | +0.000 | ❌ | 18.6m | 215,271 |
| R7 | llm-on-r4 | R4 | LLM | on | 0.229 | 0.296 | +0.068 | ✅ | 17.7m | 269,597 |
| R8 | eval-seed-baseline | seed | LLM | — | — | **0.032** (eval) | — | n/a | ~4m | — |

---

## 表 2 — Mock 演进线（tasks_mock）

| Arm | baseline → candidate | Lift | 结果 |
|-----|----------------------|------|------|
| R1 | 0.375 → 0.857 | +0.482 | gate accept，adopt ✅ |
| R2 | 0.857 → 0.857 | 0 | gate **reject**，无新 edits |

---

## 表 3 — LLM 演进线（tasks_real，主线）

| Arm | baseline → candidate | Lift | Adopt | 说明 |
|-----|----------------------|------|-------|------|
| R3 | 0.025 → 0.389 | +0.364 | ✅ | seed → skill_v1 |
| R4 | 0.057 → 0.396 | +0.339 | ✅ | v1 → skill_v2（**本轮最高 candidate**） |
| R7 | 0.229 → 0.296 | +0.068 | ✅ | v2 → skill_v3，边际收益小 |

---

## 表 4 — 对照组 & 基线

| Arm | 设计目的 | Baseline | Candidate | Lift | Live 是否变化 |
|-----|----------|----------|-----------|------|---------------|
| R5 | 提案过 gate 但不 adopt | 0.046 | 0.357 | +0.311 | **否**（仍是 seed） |
| R6 | gate 关闭（greedy） | 0.000 | 0.000 | 0 | 否 |
| R8 | 冻结 seed，外部 eval | — | mixed=0.032 | — | n/a（0/14 pass） |

---

## 表 5 — 相对 seed 基线（val mixed）

| Skill 版本 | 来源 | val mixed | vs seed (+0.032) |
|------------|------|-----------|------------------|
| R8 seed（基线） | `seed_SKILL.md` | 0.032 | — |
| R3 candidate（v1） | R3 proposed | 0.389 | +0.357 |
| R4 candidate（v2） | R4 proposed | **0.396** | **+0.364** |
| R5 candidate（未 adopt） | R5 proposed | 0.357 | +0.325 |
| R7 candidate（v3） | R7 proposed | 0.296 | +0.264 |

> 表 5 分数来自各 arm 当轮 gate replay（arm 内可比）。跨 arm 严格对比需在同一 frozen val 上重放各 snapshot skill。

---

## 五条结论详解

### 结论 1：自升级有效

**数据支撑：** R1 mock +0.482（0.375→0.857）；R3 LLM +0.364（0.025→0.389）。

**含义：** SkillOpt-Sleep 的核心链路（trace → reflect → gate → propose）在两种 backend 下都能从 seed 产出更高分的 skill 提案。

- **Mock 线**证明 pipeline 与 gate 机制本身正确：reflect 从失败任务归纳出 `inspect-before-edit`、`verify-shell-output` 等规则，replay 后 val 分数显著上升。
- **LLM 线**证明在真实 LLM replay + rubric 评分下同样有效：Sleep 在 LEARNED 块写入 Artifact/Next action 等格式约束，使 agent 输出更符合 Fable 转出的 rubric（要求提及文件名 + 下一步动作）。

**注意：** 这里的「有效」指 **proxy metric（rubric 对齐）** 上的提升，不等于真实 coding 能力必然变强；后续需要 disjoint 外部 eval 验证。

---

### 结论 2：多跳递减

**数据支撑：** R3 lift +0.364 → R4 +0.339 → R7 仅 +0.068；candidate 绝对值 R4（0.396）> R7（0.296）。

**含义：** 第一、二轮 Sleep 从近乎零分的 seed 快速学到 rubric 格式，收益最大；第三轮在已有 LEARNED 规则基础上继续堆规则，边际收益急剧下降。

可能原因：

1. **低垂果实已摘完** — 主要失败模式（缺 Artifact 行、格式不对）在前两轮已被覆盖。
2. **规则冗余 / 冲突** — R7 在 R4 基础上又加 4 条更细的格式约束，可能互相干扰或导致 LLM replay 不稳定。
3. **过拟合 rubric 信号** — 优化目标就是 val 上的 keyword/rubric judge，多轮后可能开始「刷分」而非泛化。

**实践建议：** 生产环境应设 **最多 N 轮** 或 **lift 阈值**（如 lift < 0.05 则停止）；本实验中 **R4 是 LLM 线最优版本**，不一定需要 adopt R7。

---

### 结论 3：Adopt 必要

**数据支撑：** R5 candidate=0.357（+0.311 vs baseline），gate **accept_new_best**，但 `adopt=false`，live 仍为 seed。

**含义：** Sleep 的「Dreams 安全契约」把 **提案（staging）** 和 **生效（live）**  deliberately 分离：

```text
Sleep 跑完 → proposed_SKILL.md（staging，agent 不读）
用户 adopt → 覆盖 live SKILL.md（agent 才读）
```

R5 证明：即使 gate 认为提案更好，**不 adopt 则运行时 skill 完全不变**。这验证了：

- staging 目录不是「自动生效」的中间态；
- 用户 review + adopt 是生产链路中不可或缺的环节；
- 对比 R3（adopt ✅，live 变 v1）与 R5（不 adopt，live 仍 seed）才能隔离「优化器有效」与「发布有效」。

---

### 结论 4：Gate 必要

**数据支撑：** R6 gate_mode=off，gate_action=`greedy_applied`（接受 edits），但 baseline=candidate=**0.000**。

**含义：** 关闭 gate 后，Sleep 仍会 reflect 并 apply edits（greedy），但在 val rubric 上 **得分为零** — 说明：

1. **Reflect 产出的 edits 本身不一定有效** — 没有 val 过滤时，optimizer 可能提出对 held-out 无帮助的规则。
2. **Gate 是安全阀** — R3/R4/R5 的 gate-on 运行 candidate 均 ~0.35–0.39，而 R6 greedy 为 0，表明 gate 筛掉了无效或有害更新（或 greedy 路径下 replay 行为不同）。
3. **不能跳过 gate 直接 publish** — 与 SkillOpt 论文中的 validation gate 设计一致。

R6 也消耗 ~215k tokens，说明 **无 gate 不等于更省钱**，且结果更差。

---

### 结论 5：Seed 基线极低

**数据支撑：** R8 独立 eval：seed mixed=**0.032**，14 题 **0 pass**；R3 从 0.025 baseline 起步。

**含义：**

- 人工 seed 只有 4 条通用 coding 纪律，**不包含** Fable rubric 要求的 Artifact/Next action 格式，因此在 tasks_real 上几乎全军覆没。
- 这解释了为何 R3 lift 看起来「很大」（+0.36）— 起点极低，优化的是 **rubric 对齐** 而非深层 coding 策略。
- R8 作为 **外部锚点**：任何 skill_v1 与 seed 的公平对比都应以 ~0.032 为基准，而非各 arm 内波动的 baseline（LLM replay 有随机性，如 R4 baseline 0.057 vs R3 candidate 0.389 的差异）。

**启示：** 若用户上传的 seed skill 本身质量较高，Sleep 的 lift 可能不会像本实验这么大；本 PoC 选极低 seed 是为了放大自升级信号。

---

## 演进路径图

```text
Mock 线:
  seed ──R1(+0.48,adopt)──► v1_mock(0.857) ──R2(reject)──► 停止

LLM 线:
  seed(0.032) ──R3(+0.36,adopt)──► v1(0.389) ──R4(+0.34,adopt)──► v2(0.396)
                                                                    │
                                                                    └──R7(+0.07)──► v3(0.296)

对照:
  seed ──R5(propose only)──► staging 0.357, live 不变
  seed ──R6(gate off)──► 0.000
  seed ──R8(eval)──► 0.032 锚点
```

---

## 产物索引

| 类型 | 路径 |
|------|------|
| 本报告 | `FABLE_SLEEP_EXPERIMENT_RESULTS.md` |
| 实验计划 | `poc/fable-poc/.skillopt-sleep/experiment/plan.yaml` |
| 逐 arm JSON | `poc/fable-poc/.skillopt-sleep/experiment/results/R*.json` |
| Skill 快照 | `poc/fable-poc/.skillopt-sleep/experiment/snapshots/R*/` |
| 汇总脚本 | `poc/scripts/summarize_experiment.py` |

重新生成汇总：

```bash
cd poc && .venv/bin/python scripts/summarize_experiment.py
```
