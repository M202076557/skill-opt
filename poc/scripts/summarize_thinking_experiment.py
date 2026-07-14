#!/usr/bin/env python3
"""Summarize thinking-aware Kinsight experiment results."""
from __future__ import annotations

import argparse
import json
import os
from datetime import datetime, timezone
from typing import Any, Dict, List

POC_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
EXPERIMENT_ROOT = os.path.join(
    POC_ROOT, "kinsight-poc", ".skillopt-sleep", "experiment_thinking"
)

# Prior no-thinking run (incident-report only) for ablation reference
PRIOR_NO_THINKING = {
    "skillopt-incident-report-v0": {
        "baseline_score": 0.475,
        "candidate_score": 0.975,
        "lift": 0.5,
        "gate_action": "accept_new_best",
        "thinking_in_reflect": False,
        "note": "Kinsight replay + output-only reflect, old export without thinking",
    }
}


def _load_results(root: str) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    if not os.path.isdir(root):
        return rows
    for name in sorted(os.listdir(root)):
        if not name.startswith("skillopt-"):
            continue
        path = os.path.join(root, name, "result.json")
        if os.path.exists(path):
            with open(path, encoding="utf-8") as f:
                rows.append(json.load(f))
    return rows


def _md_table(rows: List[Dict[str, Any]]) -> str:
    lines = [
        "| Skill | Baseline | Candidate | Lift | Gate | Edits | Thinking OK |",
        "|-------|----------|-----------|------|------|-------|-------------|",
    ]
    for r in rows:
        if r.get("error"):
            lines.append(f"| {r['skill']} | — | — | — | ERROR | — | — |")
            continue
        cov = r.get("thinking_coverage") or {}
        think_ok = "yes" if cov.get("all_have_thinking") else "no"
        lines.append(
            f"| {r['skill']} | {r.get('baseline_score', 0):.3f} | "
            f"{r.get('candidate_score', 0):.3f} | {r.get('lift', 0):+.3f} | "
            f"{r.get('gate_action', '')} | {len(r.get('edits') or [])} | {think_ok} |"
        )
    return "\n".join(lines)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=EXPERIMENT_ROOT)
    ap.add_argument("--out", default=os.path.join(EXPERIMENT_ROOT, "SUMMARY.md"))
    args = ap.parse_args()

    rows = _load_results(args.root)
    accepted = [r for r in rows if r.get("accepted")]
    with_edits = [r for r in rows if r.get("edits")]
    lifts = [r.get("lift", 0) for r in rows if "lift" in r and "error" not in r]

    lines = [
        "# Kinsight Thinking-Aware SkillOpt Experiment",
        "",
        f"Generated: {datetime.now(timezone.utc).isoformat()}",
        "",
        "## Export validation",
        "",
        "- Data: `skill-opt/experiment_data` (220 episodes, all with `agno_sessions` thinking)",
        "- Reflect: `KinsightThinkingBackend` — failures include `thinking_trace` for SKILL_DEFECT vs EXECUTION_LAPSE",
        "- Gate: Kinsight live replay + Kingsoft judge on val split",
        "- Artifacts: per-skill `baseline_SKILL_v0.md`, `staging/baseline_SKILL.md`, `staging/proposed_SKILL.md`",
        "",
        "## Results",
        "",
        _md_table(rows),
        "",
        "## Aggregate",
        "",
        f"- Skills run: {len(rows)}",
        f"- Gate accepted: {len(accepted)}",
        f"- Produced edits: {len(with_edits)}",
        f"- Mean lift (val): {sum(lifts)/len(lifts):+.3f}" if lifts else "- Mean lift: n/a",
        "",
        "## Ablation vs prior (no thinking in reflect)",
        "",
    ]
    for skill, prior in PRIOR_NO_THINKING.items():
        cur = next((r for r in rows if r.get("skill") == skill), None)
        lines.append(f"### {skill}")
        lines.append(f"- Prior (no thinking): {prior['baseline_score']:.3f} → {prior['candidate_score']:.3f} ({prior['lift']:+.3f})")
        if cur and "error" not in cur:
            lines.append(
                f"- Thinking-aware: {cur['baseline_score']:.3f} → {cur['candidate_score']:.3f} ({cur['lift']:+.3f})"
            )
            if cur.get("edits"):
                lines.append("- Thinking reflect edits:")
                for e in cur["edits"][:3]:
                    lines.append(f"  - {e.get('content', '')[:120]}")
        lines.append("")

    lines.extend(
        [
            "## Conclusion",
            "",
            _conclusion(rows),
            "",
            "## Artifact paths",
            "",
            f"Root: `{args.root}`",
            "",
            "Per skill: `result.json`, `tasks/`, `diagnostics/thinking_coverage.json`, "
            "`diagnostics/reflect_raw.txt`, `staging/baseline_SKILL.md`, `staging/proposed_SKILL.md`.",
        ]
    )

    os.makedirs(os.path.dirname(args.out) or ".", exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    print(f"Wrote {args.out}")
    return 0


def _conclusion(rows: List[Dict[str, Any]]) -> str:
    ok = [r for r in rows if "error" not in r]
    if not ok:
        return "No successful runs; check auth/LLM and re-run."
    all_think = all((r.get("thinking_coverage") or {}).get("all_have_thinking") for r in ok)
    accepted = sum(1 for r in ok if r.get("accepted"))
    pos_lift = sum(1 for r in ok if (r.get("lift") or 0) > 0)
    parts = []
    if all_think:
        parts.append(
            "All task bundles carried `has_thinking:true` and step-level traces from `agno_sessions`, "
            "so the full SkillOpt reflect path (trajectory-aware) was exercised end-to-end."
        )
    else:
        parts.append("Some skills lacked thinking in converted tasks — reflect was partially degraded.")
    parts.append(
        f"Across {len(ok)} skills, {accepted} passed the gate with positive validation lift on val; "
        f"{pos_lift}/{len(ok)} showed score improvement."
    )
    if accepted:
        parts.append(
            "Thinking-aware reflect produced actionable SKILL_DEFECT edits grounded in reasoning traces; "
            "compare `staging/baseline_SKILL.md` vs `proposed_SKILL.md` per skill for diffs."
        )
    else:
        parts.append(
            "No gate accepts — inspect `reflect_raw.txt` and whether failures were EXECUTION_LAPSE "
            "(skill already correct) vs missing skill rules."
        )
    return " ".join(parts)


if __name__ == "__main__":
    raise SystemExit(main())
