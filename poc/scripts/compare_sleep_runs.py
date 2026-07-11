#!/usr/bin/env python3
"""Aggregate SkillOpt-Sleep PoC nights and run controlled seed vs v1 eval.

Two layers of evidence:

1. **In-night gate scores** (from staging/report.json)
   baseline_score = live skill on val split before edits
   candidate_score = proposed skill on the same val split after edits
   => answers: "did THIS night's proposal beat the starting skill?"

2. **External eval** (--eval, optional)
   Replays a fixed val split with multiple frozen skill files under the
   same backend. => answers: "seed vs skill_v1 vs skill_v2 on the SAME tasks?"

Usage:
  python compare_sleep_runs.py                    # summary only
  python compare_sleep_runs.py --eval --mode mock # cheap sanity check
  python compare_sleep_runs.py --eval --mode kingsoft --max-tasks 14
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from dataclasses import asdict, dataclass
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

POC_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SKILLOPT_ROOT = os.path.abspath(os.path.join(POC_ROOT, "..", "SkillOpt"))
SCRIPTS_ROOT = os.path.dirname(__file__)
for p in (SKILLOPT_ROOT, SCRIPTS_ROOT):
    if p not in sys.path:
        sys.path.insert(0, p)

from skillopt_sleep.consolidate import select_gate_score  # noqa: E402
from skillopt_sleep.replay import aggregate_scores, replay_batch  # noqa: E402
from skillopt_sleep.tasks_file import load_tasks_file  # noqa: E402

import skillopt_sleep.backend as sleep_backend  # noqa: E402
from fable_mock_backend import FableMockBackend  # noqa: E402
from kscc_openai_backend import KingsoftOpenAIBackend  # noqa: E402
from llm_config import load_llm_config  # noqa: E402


PROJECT = os.path.join(POC_ROOT, "fable-poc")
STAGING_ROOT = os.path.join(PROJECT, ".skillopt-sleep", "staging")
EVAL_DIR = os.path.join(PROJECT, ".skillopt-sleep", "eval")
SEED_SKILL = os.path.join(PROJECT, "skills", "seed_SKILL.md")

# Known runs from the PoC experiment (timestamp dir -> human label)
RUN_LABELS: Dict[str, str] = {
    "20260710-234924": "night1-mock-seed",
    "20260711-001859": "night2-kingsoft-seed",
    "20260711-004341": "night3-kingsoft-seed-no-adopt",
    "20260711-011607": "night4-kingsoft-after-night2-adopt",
}


@dataclass
class NightSummary:
    staging_id: str
    label: str
    night: int
    backend: str
    n_tasks: int
    baseline_score: float
    candidate_score: float
    lift: float
    accepted: bool
    gate_action: str
    tokens_used: int
    n_skill_edits: int
    n_memory_edits: int
    live_at_start: str
    proposed_skill: str
    adopted: bool


def _read_text(path: str) -> str:
    with open(path, encoding="utf-8") as f:
        return f.read()


def _patch_backend(mode: str) -> None:
    orig = sleep_backend.get_backend

    def get_backend(name, **kwargs):
        n = (name or "mock").strip().lower()
        if n in {"mock", "fable-mock"}:
            return FableMockBackend()
        if n in {"kscc", "kscc-openai", "kingsoft", "kingsoft-openai", "openai"}:
            return KingsoftOpenAIBackend(model=kwargs.get("model") or "")
        return orig(name, **kwargs)

    sleep_backend.get_backend = get_backend


def _infer_live_at_start(staging_id: str, report: dict) -> str:
    backup = os.path.join(STAGING_ROOT, staging_id, "backup", "SKILL.md")
    if os.path.exists(backup):
        return "pre-adopt live (backed up at adopt)"
    night = report.get("night", 0)
    if night <= 2:
        return "seed (no prior adopt in this PoC)"
    return "live SKILL.md (may include prior adopt)"


def _count_edits(report: dict) -> Tuple[int, int]:
    skill = memory = 0
    for e in report.get("edits") or []:
        if e.get("target") == "skill":
            skill += 1
        elif e.get("target") == "memory":
            memory += 1
    return skill, memory


def collect_night_summaries() -> List[NightSummary]:
    rows: List[NightSummary] = []
    if not os.path.isdir(STAGING_ROOT):
        return rows
    for staging_id in sorted(os.listdir(STAGING_ROOT)):
        report_path = os.path.join(STAGING_ROOT, staging_id, "report.json")
        if not os.path.isfile(report_path):
            continue
        report = json.load(open(report_path, encoding="utf-8"))
        diag_path = os.path.join(STAGING_ROOT, staging_id, "diagnostics.json")
        backend = ""
        if os.path.isfile(diag_path):
            backend = json.load(open(diag_path, encoding="utf-8")).get("backend", "")
        skill_edits, mem_edits = _count_edits(report)
        baseline = float(report.get("baseline_score", 0))
        candidate = float(report.get("candidate_score", 0))
        proposed = os.path.join(STAGING_ROOT, staging_id, "proposed_SKILL.md")
        rows.append(
            NightSummary(
                staging_id=staging_id,
                label=RUN_LABELS.get(staging_id, staging_id),
                night=int(report.get("night", 0)),
                backend=backend or ("mock" if "234924" in staging_id else "unknown"),
                n_tasks=int(report.get("n_tasks", 0)),
                baseline_score=baseline,
                candidate_score=candidate,
                lift=round(candidate - baseline, 4),
                accepted=bool(report.get("accepted")),
                gate_action=str(report.get("gate_action", "")),
                tokens_used=int(report.get("tokens_used", 0)),
                n_skill_edits=skill_edits,
                n_memory_edits=mem_edits,
                live_at_start=_infer_live_at_start(staging_id, report),
                proposed_skill=proposed if os.path.isfile(proposed) else "",
                adopted=os.path.isdir(os.path.join(STAGING_ROOT, staging_id, "backup")),
            )
        )
    return rows


def _score_skill(
    backend,
    tasks,
    skill_path: str,
    memory: str = "",
    split: str = "val",
    metric: str = "mixed",
    w: float = 0.5,
) -> Dict[str, Any]:
    skill = _read_text(skill_path)
    sub = [t for t in tasks if t.split == split]
    if not sub:
        sub = tasks
    pairs = replay_batch(backend, sub, skill, memory)
    hard, soft = aggregate_scores(pairs)
    mixed = select_gate_score(hard, soft, metric, w)
    passed = sum(1 for _, r in pairs if r.hard >= 1.0)
    return {
        "skill_path": skill_path,
        "split": split,
        "n_tasks": len(sub),
        "hard": round(hard, 4),
        "soft": round(soft, 4),
        "mixed": round(mixed, 4),
        "passed": passed,
        "pass_rate": round(passed / max(1, len(sub)), 4),
    }


def run_external_eval(
    mode: str,
    tasks_path: str,
    skill_paths: Dict[str, str],
    split: str = "val",
    max_tasks: int = 0,
    seed: int = 42,
    holdout_fraction: float = 0.34,
) -> Dict[str, Any]:
    _patch_backend(mode)
    if mode == "kingsoft":
        llm = load_llm_config()
        backend = KingsoftOpenAIBackend(
            base_url=llm["base_url"], api_key=llm["api_key"], model=llm.get("model", "")
        )
        probe = backend._call("Reply with exactly: OK", max_tokens=16)
        if not probe:
            raise RuntimeError(f"LLM probe failed: {backend.last_call_error}")
    else:
        backend = FableMockBackend()

    tasks, _meta = load_tasks_file(tasks_path, holdout_fraction=holdout_fraction, seed=seed)
    if max_tasks:
        val = [t for t in tasks if t.split == "val"]
        train = [t for t in tasks if t.split != "val"]
        keep_train = max(0, max_tasks - len(val))
        tasks = train[:keep_train] + val

    results = {}
    for name, path in skill_paths.items():
        if not os.path.isfile(path):
            results[name] = {"error": f"missing {path}"}
            continue
        results[name] = _score_skill(backend, tasks, path, split=split)

    # pairwise lifts vs seed
    seed_key = "seed" if "seed" in results else next(iter(results))
    seed_score = results.get(seed_key, {}).get("mixed")
    lifts = {}
    if seed_score is not None:
        for name, row in results.items():
            if name == seed_key or "error" in row:
                continue
            lifts[name] = round(row.get("mixed", 0) - seed_score, 4)

    return {
        "mode": mode,
        "tasks_file": tasks_path,
        "split_scored": split,
        "n_tasks_total": len(tasks),
        "n_val": len([t for t in tasks if t.split == "val"]),
        "n_train": len([t for t in tasks if t.split == "train"]),
        "scores": results,
        "lift_vs_seed": lifts,
        "generated_at": datetime.now().isoformat(timespec="seconds"),
    }


def _default_skill_variants() -> Dict[str, str]:
    live = os.path.join(PROJECT, "SKILL.md")
    return {
        "seed": SEED_SKILL,
        "night1_proposed": os.path.join(STAGING_ROOT, "20260710-234924", "proposed_SKILL.md"),
        "night2_proposed": os.path.join(STAGING_ROOT, "20260711-001859", "proposed_SKILL.md"),
        "night3_proposed": os.path.join(STAGING_ROOT, "20260711-004341", "proposed_SKILL.md"),
        "night4_proposed": os.path.join(STAGING_ROOT, "20260711-011607", "proposed_SKILL.md"),
        "live_adopted": live,
    }


def render_markdown(summary: dict) -> str:
    lines = [
        "# SkillOpt-Sleep Fable PoC — comparison report",
        "",
        "## Skill origin (what the scores mean)",
        "",
        "| Concept | In this PoC | Production analogy |",
        "|---------|-------------|-------------------|",
        "| **Seed skill** | Hand-written `skills/seed_SKILL.md` (user-provided starting playbook) | User upload or template skill v0 |",
        "| **skill_v1** | `proposed_SKILL.md` after a Sleep night passes the gate | Draft version from offline optimizer |",
        "| **Live skill** | `fable-poc/SKILL.md` after explicit `adopt` | Published / active skill bundle |",
        "",
        "**In-night `baseline → candidate`:** replay **live skill at night start** vs **that night's proposal** on the **val (held-out) slice**. Not seed vs v1 unless the night started from seed and you compare externally.",
        "",
        "## Per-night gate results (from staging)",
        "",
        "| Label | Night | Backend | Tasks | Baseline | Candidate | Lift | Gate | Skill edits | Adopted? |",
        "|-------|-------|---------|-------|----------|-----------|------|------|-------------|----------|",
    ]
    for row in summary["nights"]:
        lines.append(
            f"| {row['label']} | {row['night']} | {row['backend']} | {row['n_tasks']} | "
            f"{row['baseline_score']:.3f} | {row['candidate_score']:.3f} | "
            f"{row['lift']:+.3f} | {row['gate_action']} | {row['n_skill_edits']} | "
            f"{'yes' if row['adopted'] else 'no'} |"
        )

    if summary.get("external_eval"):
        ev = summary["external_eval"]
        lines.extend([
            "",
            f"## External eval (same backend={ev['mode']}, split={ev['split_scored']})",
            "",
            "Fixed task set; frozen skill files replayed independently.",
            "",
            "| Skill variant | Hard | Soft | Mixed | Pass rate |",
            "|---------------|------|------|-------|-----------|",
        ])
        for name, row in ev["scores"].items():
            if "error" in row:
                lines.append(f"| {name} | — | — | — | {row['error']} |")
            else:
                lines.append(
                    f"| {name} | {row['hard']:.3f} | {row['soft']:.3f} | "
                    f"{row['mixed']:.3f} | {row['pass_rate']:.1%} ({row['passed']}/{row['n_tasks']}) |"
                )
        if ev.get("lift_vs_seed"):
            lines.extend(["", "**Lift vs seed (mixed score):**"])
            for name, lift in ev["lift_vs_seed"].items():
                lines.append(f"- {name}: {lift:+.3f}")

    lines.extend([
        "",
        "## How to read this",
        "",
        "1. **Gate lift** proves the optimizer found edits that help on the val slice *for that night's starting skill*.",
        "2. **External eval** is the fair **seed vs skill_v1** check: same tasks, same judge, same backend.",
        "3. **Adopt** copies `proposed_*` → live `SKILL.md`; it does not move files into `backup/` (backup holds the *previous* live).",
        "4. Kingsoft nights used `--max-tasks 14` which equals the val count — reflect and gate shared the same 14 tasks. For stricter science, rerun with full 40 tasks (26 train + 14 val).",
        "",
        "## Recommended controlled protocol",
        "",
        "```text",
        "seed (user skill v0)",
        "  → Sleep night on train split → proposed v1",
        "  → gate: baseline(live on val) vs candidate(proposed on val)",
        "  → user adopt → live = v1",
        "  → external eval: score seed and v1 on frozen val (and ideally disjoint test)",
        "```",
    ])
    return "\n".join(lines) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser(description="Compare SkillOpt-Sleep PoC nights")
    ap.add_argument("--eval", action="store_true", help="run external replay eval")
    ap.add_argument("--mode", choices=["mock", "kingsoft"], default="mock")
    ap.add_argument("--tasks-file", default="")
    ap.add_argument("--split", default="val", choices=["val", "train", "all"])
    ap.add_argument("--max-tasks", type=int, default=0)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--holdout-fraction", type=float, default=0.34)
    ap.add_argument("--json-only", action="store_true")
    args = ap.parse_args()

    nights = collect_night_summaries()
    payload: Dict[str, Any] = {
        "project": PROJECT,
        "seed_skill": SEED_SKILL,
        "nights": [asdict(n) for n in nights],
    }

    if args.eval:
        tasks_path = args.tasks_file or (
            os.path.join(PROJECT, "tasks", "tasks_mock.json")
            if args.mode == "mock"
            else os.path.join(PROJECT, "tasks", "tasks_real.json")
        )
        split = args.split
        if split == "all":
            split = "val"  # score all via empty filter in caller — override below
        skill_paths = _default_skill_variants()
        if args.mode == "kingsoft":
            # kingsoft is expensive; compare seed, night2, night4, live only
            skill_paths = {
                k: skill_paths[k]
                for k in ("seed", "night2_proposed", "night4_proposed", "live_adopted")
            }
        ev = run_external_eval(
            args.mode,
            tasks_path,
            skill_paths,
            split="val" if args.split != "train" else "train",
            max_tasks=args.max_tasks,
            seed=args.seed,
            holdout_fraction=args.holdout_fraction,
        )
        if args.split == "all":
            # also score train for diagnostics
            _patch_backend(args.mode)
            if args.mode == "kingsoft":
                llm = load_llm_config()
                backend = KingsoftOpenAIBackend(
                    base_url=llm["base_url"], api_key=llm["api_key"], model=llm.get("model", "")
                )
            else:
                backend = FableMockBackend()
            tasks, _ = load_tasks_file(tasks_path, holdout_fraction=args.holdout_fraction, seed=args.seed)
            ev["train_scores"] = {
                name: _score_skill(backend, tasks, path, split="train")
                for name, path in skill_paths.items()
                if os.path.isfile(path)
            }
        payload["external_eval"] = ev

    os.makedirs(EVAL_DIR, exist_ok=True)
    out_json = os.path.join(EVAL_DIR, "comparison.json")
    out_md = os.path.join(EVAL_DIR, "comparison.md")
    with open(out_json, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
    with open(out_md, "w", encoding="utf-8") as f:
        f.write(render_markdown(payload))

    if args.json_only:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        print(f"Wrote {out_json}")
        print(f"Wrote {out_md}")
        if payload.get("external_eval"):
            ev = payload["external_eval"]
            print(f"\nExternal eval ({ev['mode']}, val n={ev['n_val']}):")
            for name, row in ev["scores"].items():
                if "error" not in row:
                    print(f"  {name:18s} mixed={row['mixed']:.3f} pass={row['passed']}/{row['n_tasks']}")
            for name, lift in (ev.get("lift_vs_seed") or {}).items():
                print(f"  lift vs seed {name}: {lift:+.3f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
