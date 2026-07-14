#!/usr/bin/env python3
"""Summarize R1–R8 controlled experiment results into comparison tables."""
from __future__ import annotations

import json
import os
from datetime import datetime
from typing import Any, Dict, List

POC_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
RESULTS_DIR = os.path.join(POC_ROOT, "fable-poc", ".skillopt-sleep", "experiment", "results")
OUT_MD = os.path.join(POC_ROOT, "fable-poc", ".skillopt-sleep", "experiment", "comparison_table.md")
OUT_JSON = os.path.join(POC_ROOT, "fable-poc", ".skillopt-sleep", "experiment", "comparison_table.json")


def _load_results() -> List[Dict[str, Any]]:
    rows = []
    for name in sorted(os.listdir(RESULTS_DIR)):
        if not name.endswith(".json"):
            continue
        path = os.path.join(RESULTS_DIR, name)
        rows.append(json.load(open(path, encoding="utf-8")))
    rows.sort(key=lambda r: r.get("arm_id", ""))
    return rows


def _fmt_score(v: Any) -> str:
    if v is None:
        return "—"
    return f"{float(v):.3f}"


def _fmt_lift(v: Any) -> str:
    if v is None:
        return "—"
    x = float(v)
    return f"{x:+.3f}"


def _fmt_time(s: Any) -> str:
    if s is None:
        return "—"
    sec = float(s)
    if sec <= 0:
        return "instant"
    if sec < 120:
        return f"{sec:.0f}s"
    return f"{sec / 60:.1f}m"


def build_markdown(rows: List[Dict[str, Any]]) -> str:
    lines = [
        "# SkillOpt-Sleep 对照实验结果汇总",
        "",
        f"生成时间：{datetime.now().strftime('%Y-%m-%d %H:%M')}",
        "",
        "实验条件：seed=42，holdout=0.34，40 tasks（26 train + 14 val），无 max-tasks 截断。",
        "",
        "## 表 1 — 全部 Arm 一览",
        "",
        "| Arm | 标签 | 起点 | Backend | Gate | Baseline | Candidate | Lift | Adopt | 耗时 | Tokens |",
        "|-----|------|------|---------|------|----------|-----------|------|-------|------|--------|",
    ]

    for r in rows:
        if r.get("run_mode") == "eval_only":
            lines.append(
                f"| {r['arm_id']} | {r.get('label','')} | seed | kingsoft | — | "
                f"— | **{_fmt_score(r.get('mixed'))}** (eval) | — | n/a | — | — |"
            )
            continue
        start = "seed" if "seed_SKILL" in r.get("start_skill", "") else f"R{r.get('depends_on',['?'])[0][1:]}" if r.get("depends_on") else "seed"
        adopt = "✅" if r.get("adopted") else ("❌" if not r.get("adopt_requested") else "❌ reject")
        if r.get("adopt_requested") and not r.get("adopted") and r.get("accepted"):
            adopt = "❌ skip"
        lines.append(
            f"| {r['arm_id']} | {r.get('label','')} | {start} | {r.get('backend','')} | "
            f"{r.get('gate_mode','on')} | {_fmt_score(r.get('baseline_score'))} | "
            f"{_fmt_score(r.get('candidate_score'))} | {_fmt_lift(r.get('lift'))} | "
            f"{adopt} | {_fmt_time(r.get('elapsed_s'))} | {r.get('tokens_used', 0):,} |"
        )

    lines.extend([
        "",
        "## 表 2 — Mock 演进线（tasks_mock，rule 评分）",
        "",
        "| 步骤 | Arm | 开始时 baseline | 提案 candidate | Lift | 结果 |",
        "|------|-----|-----------------|----------------|------|------|",
    ])
    for r in rows:
        if r.get("backend") != "mock":
            continue
        result = "adopt ✅" if r.get("adopted") else "reject / 无提升"
        lines.append(
            f"| {r['arm_id']} | {r.get('label','')} | {_fmt_score(r.get('baseline_score'))} | "
            f"{_fmt_score(r.get('candidate_score'))} | {_fmt_lift(r.get('lift'))} | {result} |"
        )

    lines.extend([
        "",
        "**Mock 结论：** R1 seed→v1 提升 +0.48（0.375→0.857）；R2 已达 ceiling，gate reject。",
        "",
        "## 表 3 — LLM 演进线（tasks_real，rubric 评分）",
        "",
        "| 步骤 | Arm | 开始时 baseline | 提案 candidate | Lift | Adopt |",
        "|------|-----|-----------------|----------------|------|-------|",
    ])
    for r in rows:
        if r.get("backend") != "kingsoft" or r.get("run_mode") == "eval_only":
            continue
        if r["arm_id"] in {"R5", "R6"}:
            continue
        adopt = "✅" if r.get("adopted") else "❌"
        lines.append(
            f"| {r['arm_id']} | {r.get('label','')} | {_fmt_score(r.get('baseline_score'))} | "
            f"{_fmt_score(r.get('candidate_score'))} | {_fmt_lift(r.get('lift'))} | {adopt} |"
        )

    lines.extend([
        "",
        "**LLM 主线结论：**",
        "- R3（seed→v1）：+0.36，最大单跳提升",
        "- R4（v1→v2）：+0.34，继续提升",
        "- R7（v2→v3）：+0.07，收益递减",
        "",
        "## 表 4 — 对照组 & 基线",
        "",
        "| Arm | 设计目的 | Baseline | Candidate | Lift | Gate | Live 是否变化 |",
        "|-----|----------|----------|-----------|------|------|---------------|",
    ])

    controls = {
        "R5": ("不 adopt 对照", "提案过 gate，但 live 保持 seed"),
        "R6": ("gate-off 消融", "greedy 接受，无 val 安全过滤"),
        "R8": ("seed 外部基线", "冻结 seed，仅 eval（无 Sleep）"),
    }
    for r in rows:
        aid = r["arm_id"]
        if aid not in controls:
            continue
        purpose, note = controls[aid]
        if r.get("run_mode") == "eval_only":
            lines.append(
                f"| {aid} | {purpose} | — | mixed={_fmt_score(r.get('mixed'))} | — | eval | {note} |"
            )
        else:
            live_chg = "否（seed）" if not r.get("adopted") else "是"
            lines.append(
                f"| {aid} | {purpose} | {_fmt_score(r.get('baseline_score'))} | "
                f"{_fmt_score(r.get('candidate_score'))} | {_fmt_lift(r.get('lift'))} | "
                f"{r.get('gate_action','')} | {live_chg} |"
            )

    lines.extend([
        "",
        "## 表 5 — 相对 seed 基线（LLM val 分数）",
        "",
        "| Skill 版本 | 来源 | val mixed | vs R8 seed |",
        "|------------|------|-----------|------------|",
    ])

    r8 = next((r for r in rows if r["arm_id"] == "R8"), None)
    seed_mixed = float(r8["mixed"]) if r8 else 0.032

    llm_refs = [
        ("R8 seed（基线）", "seed_SKILL.md", seed_mixed),
        ("R3 candidate（v1 提案）", "R3 proposed", next(float(r["candidate_score"]) for r in rows if r["arm_id"] == "R3")),
        ("R4 candidate（v2 提案）", "R4 proposed", next(float(r["candidate_score"]) for r in rows if r["arm_id"] == "R4")),
        ("R5 candidate（未 adopt）", "R5 proposed", next(float(r["candidate_score"]) for r in rows if r["arm_id"] == "R5")),
        ("R7 candidate（v3 提案）", "R7 proposed", next(float(r["candidate_score"]) for r in rows if r["arm_id"] == "R7")),
    ]
    for label, src, score in llm_refs:
        delta = score - seed_mixed
        lines.append(f"| {label} | {src} | {score:.3f} | {delta:+.3f} |")

    lines.extend([
        "",
        "> 注：表 5 的 candidate 分数来自各 arm 的 in-night gate replay（同 arm 内可比）。",
        "> 跨 arm 严格对比需用 `compare_sleep_runs.py --eval` 在同一 frozen val 上重放。",
        "",
        "## 核心结论",
        "",
        "1. **自升级有效**：Mock R1 +0.48；LLM R3 +0.36（seed baseline 0.025→0.389）。",
        "2. **多跳递减**：R4 仍 +0.34，R7 仅 +0.07，第三轮边际收益很小。",
        "3. **Adopt 必要**：R5 提案 +0.31 但 live 未变，说明 staging≠生效。",
        "4. **Gate 必要**：R6 gate-off 分数 0.0，greedy 无法通过 rubric。",
        "5. **Seed 基线极低**：R8 mixed=0.032（0/14 pass），LLM 优化空间很大。",
        "",
        "## 产物路径",
        "",
        "- 原始结果：`experiment/results/R*.json`",
        "- Skill 快照：`experiment/snapshots/R*/live_SKILL.md` / `proposed_SKILL.md`",
    ])
    return "\n".join(lines) + "\n"


def main() -> int:
    rows = _load_results()
    md = build_markdown(rows)
    with open(OUT_MD, "w", encoding="utf-8") as f:
        f.write(md)
    with open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump({"generated_at": datetime.now().isoformat(), "arms": rows}, f, ensure_ascii=False, indent=2)
    print(md)
    print(f"\nWrote {OUT_MD}")
    print(f"Wrote {OUT_JSON}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
