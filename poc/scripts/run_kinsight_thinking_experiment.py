#!/usr/bin/env python3
"""Full SkillOpt-Sleep validation with thinking-aware reflect on new Kinsight export.

Runs all 7 skills_v0 skills, saves baseline_SKILL.md + all intermediates under
  poc/kinsight-poc/.skillopt-sleep/experiment_thinking/<skill_id>/

Usage:
  export KINSIGHT_AUTH_TOKEN=...
  python run_kinsight_thinking_experiment.py
  python run_kinsight_thinking_experiment.py --skill skillopt-incident-report-v0
  python summarize_thinking_experiment.py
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
    POC_ROOT, "kinsight-poc", ".skillopt-sleep", "experiment_thinking"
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
from kinsight_mock_backend import KinsightMockBackend  # noqa: E402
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
    # Preserve v0 snapshot at project root for diff
    shutil.copy2(src, os.path.join(project, "baseline_SKILL_v0.md"))
    return dst


def _ensure_tasks(data_dir: str, skill_id: str, tasks_dir: str) -> tuple[str, str]:
    os.makedirs(tasks_dir, exist_ok=True)
    mock_path = os.path.join(tasks_dir, "tasks_mock.json")
    real_path = os.path.join(tasks_dir, "tasks_real.json")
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
    return mock_path, real_path


def _thinking_coverage(tasks_path: str) -> Dict[str, Any]:
    with open(tasks_path, encoding="utf-8") as f:
        payload = json.load(f)
    tasks = payload.get("tasks") or []
    n_think = sum(1 for t in tasks if any(x == "has_thinking:true" for x in (t.get("tags") or [])))
    n_steps = sum(1 for t in tasks if "[step " in (t.get("context_excerpt") or ""))
    return {
        "n_tasks": len(tasks),
        "n_with_thinking_tag": n_think,
        "n_with_step_trace": n_steps,
        "all_have_thinking": n_think == len(tasks) and len(tasks) > 0,
    }


def _patch_thinking_backend(replay_backend: KinsightThinkingBackend) -> None:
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
    replay_backend: KinsightThinkingBackend,
    dry_run: bool = False,
) -> Dict[str, Any]:
    skill_root = os.path.join(EXPERIMENT_ROOT, skill_id)
    project = os.path.join(skill_root, "project")
    tasks_dir = os.path.join(skill_root, "tasks")
    diag_dir = os.path.join(skill_root, "diagnostics")
    os.makedirs(diag_dir, exist_ok=True)

    t0 = time.time()
    _ensure_skill(data_dir, skill_id, project)
    _, real_path = _ensure_tasks(data_dir, skill_id, tasks_dir)

    coverage = _thinking_coverage(real_path)
    with open(os.path.join(diag_dir, "thinking_coverage.json"), "w", encoding="utf-8") as f:
        json.dump(coverage, f, indent=2)

    if not coverage.get("all_have_thinking"):
        return {
            "skill": skill_id,
            "error": "missing_thinking_in_tasks",
            "coverage": coverage,
            "elapsed_s": round(time.time() - t0, 1),
        }

    cfg = load_config(
        invoked_project=project,
        projects="invoked",
        backend="kinsight-thinking",
        target_skill_path=os.path.join(project, "SKILL.md"),
        auto_adopt=False,
        progress=True,
        seed=42,
        gate_metric="mixed",
    )
    cfg.data["backend"] = "kinsight-thinking"

    tasks, meta = load_tasks_file(real_path, holdout_fraction=0.0, seed=42)
    outcome = run_sleep_cycle(cfg, seed_tasks=tasks, dry_run=dry_run)
    rep = outcome.report

    reflect_raw = getattr(replay_backend, "last_reflect_raw", "") or ""
    if reflect_raw:
        with open(os.path.join(diag_dir, "reflect_raw.txt"), "w", encoding="utf-8") as f:
            f.write(reflect_raw)

    # Preserve staging + cycle artifacts
    if outcome.staging_dir:
        _copy_tree(outcome.staging_dir, os.path.join(skill_root, "staging"))
    cycle_dir = os.path.join(project, ".skillopt-sleep")
    if os.path.isdir(cycle_dir):
        _copy_tree(cycle_dir, os.path.join(skill_root, "skillopt_sleep_state"))

    result: Dict[str, Any] = {
        "skill": skill_id,
        "mode": "kinsight-thinking",
        "data_dir": data_dir,
        "thinking_coverage": coverage,
        "n_tasks": rep.n_tasks,
        "baseline_score": rep.baseline_score,
        "candidate_score": rep.candidate_score,
        "lift": round(rep.candidate_score - rep.baseline_score, 4),
        "gate_action": rep.gate_action,
        "accepted": rep.accepted,
        "adopted": outcome.adopted,
        "staging_dir": outcome.staging_dir,
        "staging_copy": os.path.join(skill_root, "staging"),
        "edits": [e.__dict__ for e in rep.edits],
        "rejected_edits": [e.__dict__ for e in rep.rejected_edits],
        "notes": rep.notes,
        "elapsed_s": round(time.time() - t0, 1),
        "tokens_estimate": getattr(replay_backend, "_tokens", 0),
        "run_at": datetime.now(timezone.utc).isoformat(),
    }
    with open(os.path.join(skill_root, "result.json"), "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
    return result


def main() -> int:
    ap = argparse.ArgumentParser(description="Thinking-aware Kinsight SkillOpt experiment")
    ap.add_argument("--data-dir", default=os.environ.get("KINSIGHT_EXPERIMENT_DATA", DEFAULT_DATA))
    ap.add_argument("--skill", action="append", default=[], help="repeatable; default all 7")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    data_dir = os.path.abspath(args.data_dir)
    skills = args.skill or ALL_SKILLS
    os.makedirs(EXPERIMENT_ROOT, exist_ok=True)

    manifest_path = os.path.join(data_dir, "manifest.json")
    export_manifest: Dict[str, Any] = {}
    if os.path.exists(manifest_path):
        with open(manifest_path, encoding="utf-8") as f:
            export_manifest = json.load(f)

    kcfg = load_kinsight_config()
    if not kcfg.get("auth_token"):
        print("KINSIGHT_AUTH_TOKEN required", file=sys.stderr)
        return 2
    llm = load_llm_config()
    if not llm.get("base_url") or not llm.get("api_key"):
        print("kingsoft.yaml missing base_url/api_key", file=sys.stderr)
        return 2

    probe = KingsoftOpenAIBackend(
        base_url=llm["base_url"], api_key=llm["api_key"], model=llm.get("model", "")
    )
    if not probe._call("Reply with exactly: OK", max_tokens=16):
        print("Kingsoft probe failed:", probe.last_call_error, file=sys.stderr)
        return 3

    replay_backend = KinsightThinkingBackend(kinsight_cfg=kcfg, kingsoft_cfg=llm)
    _patch_thinking_backend(replay_backend)

    run_manifest = {
        "started_at": datetime.now(timezone.utc).isoformat(),
        "data_dir": data_dir,
        "export_manifest": {
            "episode_count": export_manifest.get("episode_count"),
            "episodes_with_thinking": export_manifest.get("episodes_with_thinking"),
            "thinking_source_counts": export_manifest.get("thinking_source_counts"),
        },
        "skills": skills,
        "results": [],
    }

    for i, skill_id in enumerate(skills, 1):
        print(f"\n=== [{i}/{len(skills)}] {skill_id} ===", file=sys.stderr, flush=True)
        try:
            res = run_one_skill(
                data_dir=data_dir,
                skill_id=skill_id,
                replay_backend=replay_backend,
                dry_run=args.dry_run,
            )
        except Exception as exc:
            res = {"skill": skill_id, "error": str(exc)}
        run_manifest["results"].append(res)
        if args.json:
            print(json.dumps(res, ensure_ascii=False))
        elif "error" not in res:
            print(
                f"  val {res['baseline_score']:.3f} -> {res['candidate_score']:.3f} "
                f"({res['lift']:+.3f}) gate={res['gate_action']} edits={len(res['edits'])}",
                file=sys.stderr,
                flush=True,
            )
        else:
            print(f"  ERROR: {res['error']}", file=sys.stderr, flush=True)

    run_manifest["finished_at"] = datetime.now(timezone.utc).isoformat()
    out_path = os.path.join(EXPERIMENT_ROOT, f"run_manifest_{_utc_stamp()}.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(run_manifest, f, ensure_ascii=False, indent=2)
    latest = os.path.join(EXPERIMENT_ROOT, "run_manifest_latest.json")
    shutil.copy2(out_path, latest)
    print(f"\nWrote {out_path}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
