#!/usr/bin/env python3
"""Run SkillOpt-Sleep on Kinsight experiment_data (offline validation).

Examples:
  python run_kinsight_sleep.py --skill skillopt-incident-report-v0 --mode mock --dry-run
  python run_kinsight_sleep.py --skill skillopt-incident-report-v0 --mode mock
  python run_kinsight_sleep.py --skill skillopt-incident-report-v0 --mode kingsoft --max-tasks 5
  python run_kinsight_sleep.py --skill skillopt-incident-report-v0 --mode kinsight
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import sys

POC_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SKILLOPT_ROOT = os.path.abspath(os.path.join(POC_ROOT, "..", "SkillOpt"))
SCRIPTS_ROOT = os.path.dirname(__file__)
DEFAULT_DATA = "/Users/ksc/Desktop/workstation/skill-opt/experiment_data"

for p in (SKILLOPT_ROOT, SCRIPTS_ROOT):
    if p not in sys.path:
        sys.path.insert(0, p)

from skillopt_sleep.config import load_config  # noqa: E402
from skillopt_sleep.cycle import run_sleep_cycle  # noqa: E402
from skillopt_sleep.staging import adopt as adopt_staging  # noqa: E402
from skillopt_sleep.staging import latest_staging  # noqa: E402
from skillopt_sleep.tasks_file import load_tasks_file  # noqa: E402

from convert_kinsight_tasks import main as convert_main  # noqa: E402
from kinsight_mock_backend import KinsightMockBackend  # noqa: E402
from kinsight_config import load_kinsight_config  # noqa: E402
from kinsight_replay_backend import KinsightReplayBackend  # noqa: E402

import skillopt_sleep.backend as sleep_backend  # noqa: E402
import skillopt_sleep.cycle as sleep_cycle  # noqa: E402


def _ensure_skill_md(data_dir: str, skill_id: str, project: str) -> str:
    src = os.path.join(data_dir, "skills_v0", skill_id, "SKILL.md")
    dst = os.path.join(project, "SKILL.md")
    if not os.path.exists(src):
        raise FileNotFoundError(src)
    os.makedirs(project, exist_ok=True)
    shutil.copy2(src, dst)
    return dst


def _ensure_tasks(data_dir: str, skill_id: str, out_dir: str) -> tuple[str, str]:
    mock_path = os.path.join(out_dir, "tasks_mock.json")
    real_path = os.path.join(out_dir, "tasks_real.json")
    if not (os.path.exists(mock_path) and os.path.exists(real_path)):
        argv = [
            "convert_kinsight_tasks.py",
            "--data-dir",
            data_dir,
            "--skill",
            skill_id,
            "--out-dir",
            out_dir,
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
        if n in {"mock", "fable-mock", "kinsight-mock"}:
            return KinsightMockBackend()
        return orig(name, **kwargs)

    sleep_backend.get_backend = get_backend
    sleep_cycle.get_backend = get_backend


def main() -> int:
    ap = argparse.ArgumentParser(description="Kinsight experiment_data → SkillOpt-Sleep")
    ap.add_argument("--data-dir", default=os.environ.get("KINSIGHT_EXPERIMENT_DATA", DEFAULT_DATA))
    ap.add_argument("--skill", default="skillopt-incident-report-v0")
    ap.add_argument("--project", default=os.path.join(POC_ROOT, "kinsight-poc"))
    ap.add_argument("--mode", choices=["mock", "kingsoft", "kinsight"], default="mock")
    ap.add_argument("--tasks-file", default="")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--auto-adopt", action="store_true")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--max-tasks", type=int, default=0)
    args = ap.parse_args()

    data_dir = os.path.abspath(args.data_dir)
    project = os.path.abspath(args.project)
    tasks_dir = os.path.join(project, "tasks")

    _ensure_skill_md(data_dir, args.skill, project)
    mock_path, real_path = _ensure_tasks(data_dir, args.skill, tasks_dir)
    tasks_path = args.tasks_file or (
        mock_path if args.mode == "mock" else real_path
    )

    backend_name = {
        "mock": "kinsight-mock",
        "kingsoft": "kingsoft-openai",
        "kinsight": "kinsight-replay",
    }[args.mode]

    cfg = load_config(
        invoked_project=project,
        projects="invoked",
        backend=backend_name,
        target_skill_path=os.path.join(project, "SKILL.md"),
        auto_adopt=args.auto_adopt,
        progress=True,
        seed=42,
        gate_metric="mixed",
    )
    if args.max_tasks:
        cfg.data["max_tasks_per_night"] = args.max_tasks

    llm = None
    if args.mode in {"kingsoft", "kinsight"}:
        try:
            from kscc_openai_backend import KingsoftOpenAIBackend  # noqa: E402
            from llm_config import load_llm_config  # noqa: E402
        except ImportError as exc:
            print(f"LLM backend deps missing: {exc}", file=sys.stderr)
            return 2

        llm = load_llm_config()
        if not llm.get("base_url") or not llm.get("api_key"):
            print("LLM config missing base_url or api_key (kingsoft.yaml)", file=sys.stderr)
            return 2

    if args.mode == "kinsight":
        kcfg = load_kinsight_config()
        if not kcfg.get("base_url") or not kcfg.get("user_id") or not kcfg.get("auth_token"):
            print(
                "Kinsight config missing base_url/user_id/auth_token. "
                "Set KINSIGHT_AUTH_TOKEN + KINSIGHT_USER_ID or poc/config/kinsight.yaml",
                file=sys.stderr,
            )
            return 2
        if not llm:
            return 2

        probe_llm = KingsoftOpenAIBackend(
            base_url=llm["base_url"], api_key=llm["api_key"], model=llm.get("model", "")
        )
        probe_text = probe_llm._call("Reply with exactly: OK", max_tokens=16)
        if not probe_text:
            print(
                "Kingsoft judge LLM probe failed:",
                probe_llm.last_call_error or probe_llm.last_http_error,
                file=sys.stderr,
            )
            return 3

        replay_backend = KinsightReplayBackend(kinsight_cfg=kcfg, kingsoft_cfg=llm)
        agent_id = None
        for line in open(tasks_path, encoding="utf-8"):
            if "agent_release:" in line:
                import re as _re

                m = _re.search(r"agent_release:([0-9a-f-]{36})", line)
                if m:
                    agent_id = m.group(1)
                    break
        if agent_id:
            probe_msg = "[SKILLOPT task=probe split=train]\n只回复 OK\nmetadata={\"skillopt\":true}"
            probe_resp = replay_backend._run_agent(agent_id, probe_msg)
            if not probe_resp:
                print(
                    "Kinsight replay probe failed:",
                    replay_backend.last_replay_error,
                    file=sys.stderr,
                )
                return 4
            print(f"[kinsight-sleep] replay probe OK agent={agent_id}", file=sys.stderr)

        orig = sleep_backend.get_backend

        def get_backend(name, **kwargs):
            n = (name or "").strip().lower()
            if n in {"kinsight", "kinsight-replay", "kinsight-hybrid"}:
                return replay_backend
            if n in {"mock", "kinsight-mock"}:
                return KinsightMockBackend()
            if n in {"kscc", "kscc-openai", "kingsoft", "kingsoft-openai", "openai"}:
                return KingsoftOpenAIBackend(model=kwargs.get("model") or "")
            return orig(name, **kwargs)

        sleep_backend.get_backend = get_backend
        sleep_cycle.get_backend = get_backend
        cfg.data["model"] = probe_llm.deployment
        cfg.data["backend"] = "kinsight-replay"

    elif args.mode == "kingsoft":
        orig = sleep_backend.get_backend

        def get_backend(name, **kwargs):
            n = (name or "").strip().lower()
            if n in {"kscc", "kscc-openai", "kingsoft", "kingsoft-openai", "openai"}:
                return KingsoftOpenAIBackend(model=kwargs.get("model") or "")
            if n in {"mock", "kinsight-mock"}:
                return KinsightMockBackend()
            return orig(name, **kwargs)

        sleep_backend.get_backend = get_backend
        sleep_cycle.get_backend = get_backend

        probe = KingsoftOpenAIBackend(
            base_url=llm["base_url"], api_key=llm["api_key"], model=llm.get("model", "")
        )
        probe_text = probe._call("Reply with exactly: OK", max_tokens=16)
        if not probe_text:
            print(
                "Kingsoft OpenAPI probe failed:",
                probe.last_call_error or probe.last_http_error,
                file=sys.stderr,
            )
            return 3
        cfg.data["model"] = probe.deployment
        cfg.data["backend"] = "kingsoft-openai"
    else:
        _patch_backend(args.mode)

    tasks, meta = load_tasks_file(tasks_path, holdout_fraction=0.0, seed=42)
    if args.max_tasks and len(tasks) > args.max_tasks:
        val = [t for t in tasks if t.split == "val"]
        test = [t for t in tasks if t.split == "test"]
        train = [t for t in tasks if t.split == "train"]
        keep_train = max(0, args.max_tasks - len(val) - len(test))
        tasks = train[:keep_train] + val + test

    outcome = run_sleep_cycle(cfg, seed_tasks=tasks, dry_run=args.dry_run)
    rep = outcome.report

    result = {
        "skill": args.skill,
        "mode": args.mode,
        "dry_run": args.dry_run,
        "tasks_file": tasks_path,
        "n_tasks": rep.n_tasks,
        "baseline_score": rep.baseline_score,
        "candidate_score": rep.candidate_score,
        "lift": round(rep.candidate_score - rep.baseline_score, 4),
        "gate_action": rep.gate_action,
        "accepted": rep.accepted,
        "adopted": outcome.adopted,
        "staging_dir": outcome.staging_dir,
        "edits": [e.__dict__ for e in rep.edits],
        "rejected_edits": [e.__dict__ for e in rep.rejected_edits],
        "notes": rep.notes,
    }

    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(f"[kinsight-sleep] skill={args.skill} mode={args.mode}")
        print(
            f"[kinsight-sleep] val score {rep.baseline_score:.3f} -> {rep.candidate_score:.3f} "
            f"({result['lift']:+.3f}) gate={rep.gate_action} accepted={rep.accepted}"
        )
        for e in rep.edits:
            print(f"  + [{e.target}/{e.op}] {_short(e.content, 100)}")
        if rep.rejected_edits:
            print("[kinsight-sleep] rejected:")
            for e in rep.rejected_edits:
                print(f"  - [{e.target}/{e.op}] {_short(e.content, 100)}")
        if outcome.staging_dir:
            print(f"[kinsight-sleep] staged: {outcome.staging_dir}")
            if not outcome.adopted and not args.dry_run:
                print("[kinsight-sleep] review proposed_SKILL.md, then adopt if desired")

    return 0 if rep.accepted or args.dry_run else 1


def _short(text: str, n: int) -> str:
    text = (text or "").strip()
    return text if len(text) <= n else text[: n - 1] + "…"


if __name__ == "__main__":
    raise SystemExit(main())
