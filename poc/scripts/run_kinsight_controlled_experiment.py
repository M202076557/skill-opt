#!/usr/bin/env python3
"""Kinsight SkillOpt v2: OVERRIDE edits, body replace, export baseline, ablation.

Improvements over v1:
  - Reflect prompt: OVERRIDE rules + body-line replace (not YAML mimic)
  - apply_kinsight_skill_edits: replace conflicting body lines
  - Val baseline from ``episodes/episodes_scored.jsonl`` (val split, mean per task)
  - Ablation: --reflect-mode thinking|output|both (incident-report)

Usage:
  export KINSIGHT_AUTH_TOKEN=...
  python run_kinsight_controlled_experiment.py --skill skillopt-incident-report-v0 --reflect-mode both
  python run_kinsight_controlled_experiment.py   # all 7 skills, thinking
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
import time
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

POC_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SKILLOPT_ROOT = os.path.abspath(os.path.join(POC_ROOT, "..", "SkillOpt"))
SCRIPTS_ROOT = os.path.dirname(__file__)
DEFAULT_DATA = "/Users/ksc/Desktop/workstation/skill-opt/experiment_data"
EXPERIMENT_ROOT = os.path.join(
    POC_ROOT, "kinsight-poc", ".skillopt-sleep", "experiment_thinking_v2"
)

ALL_SKILLS = [
    "skillopt-trace-summarize-v0",
    "skillopt-trace-slow-path-v0",
    "skillopt-alert-classify-v0",
    "skillopt-list-recent-errors-v0",
    "skillopt-triage-runbook-v0",
    "skillopt-query-trace-by-id-v0",
    "skillopt-incident-report-v0",
]

for p in (SKILLOPT_ROOT, SCRIPTS_ROOT):
    if p not in sys.path:
        sys.path.insert(0, p)

from skillopt_sleep.config import load_config  # noqa: E402
from skillopt_sleep.cycle import run_sleep_cycle  # noqa: E402
from skillopt_sleep.tasks_file import load_tasks_file  # noqa: E402

from convert_kinsight_tasks import main as convert_main  # noqa: E402
from kinsight_config import load_kinsight_config  # noqa: E402
from kinsight_export_baseline import build_export_baseline_for_tasks  # noqa: E402
from kinsight_mock_backend import KinsightMockBackend  # noqa: E402
from kinsight_replay_backend import KinsightReplayBackend  # noqa: E402
from kinsight_skill_edits import patch_apply_edits_for_kinsight  # noqa: E402
from kinsight_thinking_backend import KinsightThinkingBackend  # noqa: E402
from kscc_openai_backend import KingsoftOpenAIBackend  # noqa: E402
from llm_config import load_llm_config  # noqa: E402

import skillopt_sleep.backend as sleep_backend  # noqa: E402
import skillopt_sleep.cycle as sleep_cycle  # noqa: E402


def _utc_stamp() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")


def _ensure_skill(data_dir: str, skill_id: str, project: str) -> str:
    src = os.path.join(data_dir, "skills_v0", skill_id, "SKILL.md")
    dst = os.path.join(project, "SKILL.md")
    if not os.path.exists(src):
        raise FileNotFoundError(src)
    os.makedirs(project, exist_ok=True)
    shutil.copy2(src, dst)
    shutil.copy2(src, os.path.join(project, "baseline_SKILL_v0.md"))
    return dst


def _ensure_tasks(data_dir: str, skill_id: str, tasks_dir: str) -> str:
    os.makedirs(tasks_dir, exist_ok=True)
    argv = [
        "convert_kinsight_tasks.py",
        "--data-dir",
        data_dir,
        "--skill",
        skill_id,
        "--out-dir",
        tasks_dir,
    ]
    old_argv = sys.argv
    try:
        sys.argv = argv
        rc = convert_main()
    finally:
        sys.argv = old_argv
    if rc != 0:
        raise RuntimeError(f"task conversion failed for {skill_id}")
    return os.path.join(tasks_dir, "tasks_real.json")


def _thinking_coverage(tasks_path: str) -> Dict[str, Any]:
    with open(tasks_path, encoding="utf-8") as f:
        payload = json.load(f)
    tasks = payload.get("tasks") or []
    n_think = sum(1 for t in tasks if any(x == "has_thinking:true" for x in (t.get("tags") or [])))
    return {
        "n_tasks": len(tasks),
        "n_with_thinking_tag": n_think,
        "all_have_thinking": n_think == len(tasks) and len(tasks) > 0,
    }


def _patch_backend(replay_backend) -> None:
    orig = sleep_backend.get_backend

    def get_backend(name, **kwargs):
        n = (name or "").strip().lower()
        if n in {"kinsight", "kinsight-replay", "kinsight-hybrid", "kinsight-thinking"}:
            return replay_backend
        if n in {"mock", "kinsight-mock"}:
            return KinsightMockBackend()
        if n in {"kscc", "kscc-openai", "kingsoft", "kingsoft-openai", "openai"}:
            return KingsoftOpenAIBackend(model=kwargs.get("model") or "")
        return orig(name, **kwargs)

    sleep_backend.get_backend = get_backend
    sleep_cycle.get_backend = get_backend


def _copy_tree(src: str, dst: str) -> None:
    if not src or not os.path.isdir(src):
        return
    if os.path.exists(dst):
        shutil.rmtree(dst)
    shutil.copytree(src, dst)


def run_one_skill(
    *,
    data_dir: str,
    skill_id: str,
    reflect_mode: str,
    replay_backend,
    export_baseline: bool,
    dry_run: bool = False,
) -> Dict[str, Any]:
    arm = reflect_mode
    skill_root = os.path.join(EXPERIMENT_ROOT, skill_id, arm)
    project = os.path.join(skill_root, "project")
    tasks_dir = os.path.join(skill_root, "tasks")
    diag_dir = os.path.join(skill_root, "diagnostics")
    os.makedirs(diag_dir, exist_ok=True)

    t0 = time.time()
    _ensure_skill(data_dir, skill_id, project)
    real_path = _ensure_tasks(data_dir, skill_id, tasks_dir)

    coverage = _thinking_coverage(real_path)
    with open(os.path.join(diag_dir, "thinking_coverage.json"), "w", encoding="utf-8") as f:
        json.dump(coverage, f, indent=2)

    backend_name = "kinsight-thinking" if reflect_mode == "thinking" else "kinsight-replay"
    cfg = load_config(
        invoked_project=project,
        projects="invoked",
        backend=backend_name,
        target_skill_path=os.path.join(project, "SKILL.md"),
        auto_adopt=False,
        progress=True,
        seed=42,
        gate_metric="mixed",
    )
    cfg.data["backend"] = backend_name
    cfg.data["evolve_memory"] = False
    cfg.data["evolve_skill"] = True

    tasks, _meta = load_tasks_file(real_path, holdout_fraction=0.0, seed=42)

    baseline_val_detail: List[Dict[str, Any]] = []
    export_meta: Dict[str, Any] = {}
    if export_baseline:
        scores, ep_path, missing = build_export_baseline_for_tasks(data_dir, tasks, split="val")
        cfg.data["export_baseline_scores"] = scores
        val_ids = [t.id for t in tasks if (t.split or "") == "val"]
        baseline_val_detail = [
            {"task_id": tid, "soft": float(scores.get(tid, 0.0))} for tid in val_ids
        ]
        export_meta = {
            "episodes_path": ep_path,
            "split": "val",
            "scores": scores,
            "missing_task_ids": missing,
        }
        if missing:
            print(
                f"[exp] warning: no verifier scores for val tasks {missing} in {ep_path}",
                file=sys.stderr,
            )
        if not scores:
            print(
                f"[exp] warning: export baseline empty ({ep_path}); "
                "baseline will be 0 unless you use --no-export-baseline",
                file=sys.stderr,
            )
        with open(os.path.join(diag_dir, "export_baseline_scores.json"), "w", encoding="utf-8") as f:
            json.dump(export_meta, f, indent=2)
    outcome = run_sleep_cycle(cfg, seed_tasks=tasks, dry_run=dry_run)
    rep = outcome.report

    reflect_raw = getattr(replay_backend, "last_reflect_raw", "") or ""
    if reflect_raw:
        with open(os.path.join(diag_dir, "reflect_raw.txt"), "w", encoding="utf-8") as f:
            f.write(reflect_raw)

    if outcome.staging_dir:
        _copy_tree(outcome.staging_dir, os.path.join(skill_root, "staging"))

    result: Dict[str, Any] = {
        "skill": skill_id,
        "reflect_mode": reflect_mode,
        "export_baseline": export_baseline,
        "export_meta": export_meta,
        "baseline_val_detail": baseline_val_detail,
        "thinking_coverage": coverage,
        "n_tasks": rep.n_tasks,
        "baseline_score": rep.baseline_score,
        "candidate_score": rep.candidate_score,
        "lift": round(rep.candidate_score - rep.baseline_score, 4),
        "gate_action": rep.gate_action,
        "accepted": rep.accepted,
        "edits": [e.__dict__ for e in rep.edits],
        "rejected_edits": [e.__dict__ for e in rep.rejected_edits],
        "staging_dir": outcome.staging_dir,
        "elapsed_s": round(time.time() - t0, 1),
        "run_at": datetime.now(timezone.utc).isoformat(),
    }
    with open(os.path.join(skill_root, "result.json"), "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
    return result


def main() -> int:
    ap = argparse.ArgumentParser(description="Kinsight SkillOpt v2 controlled experiment")
    ap.add_argument("--data-dir", default=os.environ.get("KINSIGHT_EXPERIMENT_DATA", DEFAULT_DATA))
    ap.add_argument("--skill", action="append", default=[])
    ap.add_argument(
        "--reflect-mode",
        choices=["thinking", "output", "both"],
        default="thinking",
        help="both: run incident-report with thinking+output arms",
    )
    ap.add_argument("--no-export-baseline", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    data_dir = os.path.abspath(args.data_dir)
    skills = args.skill or ALL_SKILLS
    export_baseline = not args.no_export_baseline
    os.makedirs(EXPERIMENT_ROOT, exist_ok=True)

    patch_apply_edits_for_kinsight()

    kcfg = load_kinsight_config()
    if not kcfg.get("auth_token"):
        print("KINSIGHT_AUTH_TOKEN required", file=sys.stderr)
        return 2
    llm = load_llm_config()
    if not llm.get("base_url") or not llm.get("api_key"):
        print("kingsoft.yaml missing", file=sys.stderr)
        return 2

    probe = KingsoftOpenAIBackend(
        base_url=llm["base_url"], api_key=llm["api_key"], model=llm.get("model", "")
    )
    probe_text = ""
    for _ in range(3):
        probe_text = probe._call("Reply with exactly: OK", max_tokens=16)
        if probe_text:
            break
        time.sleep(2)
    if not probe_text:
        print("Kingsoft probe failed:", probe.last_call_error, file=sys.stderr)
        return 3

    run_manifest: Dict[str, Any] = {
        "started_at": datetime.now(timezone.utc).isoformat(),
        "version": "v2",
        "fixes": ["override_reflect", "body_replace", "export_baseline", "ablation"],
        "reflect_mode": args.reflect_mode,
        "export_baseline": export_baseline,
        "results": [],
    }

    for skill_id in skills:
        modes: List[str]
        if args.reflect_mode == "both" and skill_id == "skillopt-incident-report-v0":
            modes = ["thinking", "output"]
        elif args.reflect_mode == "both":
            modes = ["thinking"]
        else:
            modes = [args.reflect_mode]

        for mode in modes:
            print(f"\n=== {skill_id} [{mode}] ===", file=sys.stderr, flush=True)
            backend = (
                KinsightThinkingBackend(kinsight_cfg=kcfg, kingsoft_cfg=llm)
                if mode == "thinking"
                else KinsightReplayBackend(kinsight_cfg=kcfg, kingsoft_cfg=llm)
            )
            _patch_backend(backend)
            try:
                res = run_one_skill(
                    data_dir=data_dir,
                    skill_id=skill_id,
                    reflect_mode=mode,
                    replay_backend=backend,
                    export_baseline=export_baseline,
                    dry_run=args.dry_run,
                )
            except Exception as exc:
                res = {"skill": skill_id, "reflect_mode": mode, "error": str(exc)}
            run_manifest["results"].append(res)
            if "error" not in res:
                print(
                    f"  val {res['baseline_score']:.3f} -> {res['candidate_score']:.3f} "
                    f"({res['lift']:+.3f}) gate={res['gate_action']} accepted={res['accepted']}",
                    file=sys.stderr,
                    flush=True,
                )

    run_manifest["finished_at"] = datetime.now(timezone.utc).isoformat()
    out_path = os.path.join(EXPERIMENT_ROOT, f"run_manifest_{_utc_stamp()}.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(run_manifest, f, ensure_ascii=False, indent=2)
    shutil.copy2(out_path, os.path.join(EXPERIMENT_ROOT, "run_manifest_latest.json"))
    _write_summary(run_manifest)
    print(f"\nWrote {out_path}", file=sys.stderr)
    return 0


def _write_summary(manifest: Dict[str, Any]) -> None:
    lines = [
        "# Kinsight SkillOpt v2 Experiment",
        "",
        f"Generated: {datetime.now(timezone.utc).isoformat()}",
        "",
        "## Fixes applied",
        "- OVERRIDE reflect prompt + body-line replace via `kinsight_skill_edits`",
        "- Val baseline from `episodes/episodes_scored.jsonl` (val split verifier scores)",
        "- `evolve_memory=False` (skill-only edits)",
        "- Ablation: thinking vs output reflect (same edit format)",
        "",
        "## Results",
        "",
        "| Skill | Mode | Baseline | Candidate | Lift | Gate | Accepted |",
        "|-------|------|----------|-----------|------|------|----------|",
    ]
    for r in manifest.get("results") or []:
        if r.get("error"):
            lines.append(f"| {r.get('skill')} | {r.get('reflect_mode')} | — | — | — | ERROR | — |")
            continue
        lines.append(
            f"| {r['skill']} | {r.get('reflect_mode','')} | {r['baseline_score']:.3f} | "
            f"{r['candidate_score']:.3f} | {r['lift']:+.3f} | {r['gate_action']} | {r['accepted']} |"
        )
    accepted = sum(1 for r in manifest.get("results") or [] if r.get("accepted"))
    lines.extend(["", f"**Gate accepted: {accepted}**", ""])
    path = os.path.join(EXPERIMENT_ROOT, "SUMMARY.md")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))


if __name__ == "__main__":
    raise SystemExit(main())
