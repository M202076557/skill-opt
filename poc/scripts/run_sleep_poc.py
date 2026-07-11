#!/usr/bin/env python3
"""Run SkillOpt-Sleep PoC with Fable-converted tasks.

Examples:
  python run_sleep_poc.py --mode mock --dry-run
  python run_sleep_poc.py --mode mock
  python run_sleep_poc.py --mode kscc --max-tasks 10
"""
from __future__ import annotations

import argparse
import json
import os
import sys

POC_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SKILLOPT_ROOT = os.path.abspath(os.path.join(POC_ROOT, "..", "SkillOpt"))
SCRIPTS_ROOT = os.path.dirname(__file__)
for p in (SKILLOPT_ROOT, SCRIPTS_ROOT):
    if p not in sys.path:
        sys.path.insert(0, p)

from skillopt_sleep.config import load_config  # noqa: E402
from skillopt_sleep.cycle import run_sleep_cycle  # noqa: E402
from skillopt_sleep.staging import adopt as adopt_staging  # noqa: E402
from skillopt_sleep.staging import latest_staging  # noqa: E402
from skillopt_sleep.tasks_file import load_tasks_file  # noqa: E402

from convert_fable_traces import main as convert_main  # noqa: E402
from fable_mock_backend import FableMockBackend  # noqa: E402
from kscc_openai_backend import KingsoftOpenAIBackend
from llm_config import load_llm_config  # noqa: E402
import skillopt_sleep.backend as sleep_backend  # noqa: E402
import skillopt_sleep.cycle as sleep_cycle  # noqa: E402


def _ensure_tasks(limit: int, holdout_fraction: float, seed: int) -> tuple[str, str]:
    tasks_dir = os.path.join(POC_ROOT, "fable-poc", "tasks")
    mock_path = os.path.join(tasks_dir, "tasks_mock.json")
    real_path = os.path.join(tasks_dir, "tasks_real.json")
    if not (os.path.exists(mock_path) and os.path.exists(real_path)):
        argv = [
            "convert_fable_traces.py",
            "--out-dir",
            tasks_dir,
            "--limit",
            str(limit),
            "--seed",
            str(seed),
            "--holdout-fraction",
            str(holdout_fraction),
        ]
        old_argv = sys.argv
        try:
            sys.argv = argv
            rc = convert_main()
        finally:
            sys.argv = old_argv
        if rc != 0:
            raise RuntimeError("task conversion failed")
    return mock_path, real_path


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
    sleep_cycle.get_backend = get_backend


def main() -> int:
    ap = argparse.ArgumentParser(description="Run Fable -> Sleep PoC")
    ap.add_argument("--mode", choices=["mock", "kscc", "kingsoft"], default="mock")
    ap.add_argument("--project", default=os.path.join(POC_ROOT, "fable-poc"))
    ap.add_argument("--tasks-file", default="", help="override tasks json path")
    ap.add_argument("--limit", type=int, default=40, help="convert at most N fable sessions")
    ap.add_argument("--max-tasks", type=int, default=0, help="cap tasks for this sleep run")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--auto-adopt", action="store_true")
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--holdout-fraction", type=float, default=0.34)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    project = os.path.abspath(args.project)
    mock_path, real_path = _ensure_tasks(args.limit, args.holdout_fraction, args.seed)
    tasks_path = args.tasks_file or (mock_path if args.mode == "mock" else real_path)

    cfg = load_config(
        invoked_project=project,
        projects="invoked",
        backend="fable-mock" if args.mode == "mock" else "kingsoft-openai",
        target_skill_path=os.path.join(project, "SKILL.md"),
        auto_adopt=args.auto_adopt,
        progress=True,
        seed=args.seed,
        holdout_fraction=args.holdout_fraction,
        val_fraction=args.holdout_fraction,
    )
    if args.max_tasks:
        cfg.data["max_tasks_per_night"] = args.max_tasks

    if args.mode in {"kscc", "kingsoft"}:
        llm = load_llm_config()
        if not llm.get("base_url") or not llm.get("api_key"):
            print("LLM config missing base_url or api_key", file=sys.stderr)
            return 2
        probe = KingsoftOpenAIBackend(
            base_url=llm["base_url"], api_key=llm["api_key"], model=llm.get("model", "")
        )
        probe_text = probe._call("Reply with exactly: OK", max_tokens=16)
        if not probe_text:
            print(
                "Kingsoft OpenAPI probe failed before sleep run:",
                probe.last_call_error or probe.last_http_error,
                file=sys.stderr,
            )
            print(f"config source: {llm.get('source')}", file=sys.stderr)
            return 3
        cfg.data["model"] = probe.deployment
        cfg.data["backend"] = "kingsoft-openai"

    _patch_backend(args.mode)

    tasks, meta = load_tasks_file(
        tasks_path,
        holdout_fraction=cfg.get("holdout_fraction", 0.34),
        seed=cfg.get("seed", 42),
    )
    if args.max_tasks and len(tasks) > args.max_tasks:
        # Keep val split if possible
        val = [t for t in tasks if t.split == "val"]
        train = [t for t in tasks if t.split != "val"]
        keep_train = max(0, args.max_tasks - len(val))
        tasks = train[:keep_train] + val

    outcome = run_sleep_cycle(cfg, seed_tasks=tasks, dry_run=args.dry_run)
    rep = outcome.report

    if args.json:
        payload = {
            "mode": args.mode,
            "tasks_file": tasks_path,
            "n_tasks": rep.n_tasks,
            "baseline": rep.baseline_score,
            "candidate": rep.candidate_score,
            "gate_action": rep.gate_action,
            "accepted": rep.accepted,
            "staging_dir": outcome.staging_dir,
            "adopted": outcome.adopted,
            "notes": rep.notes,
        }
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        print(f"[poc] mode={args.mode} tasks={rep.n_tasks} sessions={rep.n_sessions}")
        print(
            f"[poc] held-out {rep.baseline_score:.3f} -> {rep.candidate_score:.3f} "
            f"=> {rep.gate_action} accepted={rep.accepted}"
        )
        if outcome.staging_dir:
            print(f"[poc] staged: {outcome.staging_dir}")
            prop = os.path.join(outcome.staging_dir, "proposed_SKILL.md")
            if os.path.exists(prop):
                print(f"[poc] proposed skill: {prop}")
        for note in rep.notes:
            print(f"[poc] note: {note}")

    if args.auto_adopt and outcome.staging_dir and rep.accepted and not outcome.adopted:
        updated = adopt_staging(outcome.staging_dir)
        print(f"[poc] auto-adopted: {updated}")
    elif rep.accepted and outcome.staging_dir and not args.dry_run:
        print("[poc] review staging, then: python run_sleep_poc.py --mode mock --adopt-only")

    return 0 if rep.n_tasks else 1


if __name__ == "__main__":
    raise SystemExit(main())
