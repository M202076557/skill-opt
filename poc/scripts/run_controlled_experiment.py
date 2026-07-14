#!/usr/bin/env python3
"""Run the SkillOpt-Sleep Fable controlled experiment (R1–R8).

Experiment plan: fable-poc/.skillopt-sleep/experiment/plan.yaml

Examples:
  python run_controlled_experiment.py --list
  python run_controlled_experiment.py --arm R1
  python run_controlled_experiment.py --arm R1 R3 R5          # isolated arms
  python run_controlled_experiment.py --track mock            # R1 → R2
  python run_controlled_experiment.py --track llm             # R3 → R4 → R7
  python run_controlled_experiment.py --all --skip-completed
  python run_controlled_experiment.py --arm R8                # seed baseline eval only
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import sys
import time
from datetime import datetime
from typing import Any, Dict, List, Optional

POC_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SKILLOPT_ROOT = os.path.abspath(os.path.join(POC_ROOT, "..", "SkillOpt"))
SCRIPTS_ROOT = os.path.dirname(__file__)
for p in (SKILLOPT_ROOT, SCRIPTS_ROOT):
    if p not in sys.path:
        sys.path.insert(0, p)

from skillopt_sleep.config import load_config  # noqa: E402
from skillopt_sleep.consolidate import select_gate_score  # noqa: E402
from skillopt_sleep.cycle import run_sleep_cycle  # noqa: E402
from skillopt_sleep.replay import aggregate_scores, replay_batch  # noqa: E402
from skillopt_sleep.staging import adopt as adopt_staging  # noqa: E402
from skillopt_sleep.tasks_file import load_tasks_file  # noqa: E402

import skillopt_sleep.backend as sleep_backend  # noqa: E402
import skillopt_sleep.cycle as sleep_cycle  # noqa: E402

from convert_fable_traces import main as convert_main  # noqa: E402
from fable_mock_backend import FableMockBackend  # noqa: E402
from kscc_openai_backend import KingsoftOpenAIBackend  # noqa: E402
from llm_config import load_llm_config  # noqa: E402


PROJECT = os.path.join(POC_ROOT, "fable-poc")
PLAN_PATH = os.path.join(PROJECT, ".skillopt-sleep", "experiment", "plan.yaml")
EXP_ROOT = os.path.join(PROJECT, ".skillopt-sleep", "experiment")
RESULTS_DIR = os.path.join(EXP_ROOT, "results")
SNAPSHOTS_DIR = os.path.join(EXP_ROOT, "snapshots")

DEFAULT_SEED = 42
DEFAULT_HOLDOUT = 0.34
DEFAULT_LIMIT = 40

TRACKS = {
    "mock": ["R1", "R2"],
    "llm": ["R3", "R4", "R7"],
    "controls": ["R5", "R6"],
    "baseline": ["R8"],
}


def _read_text(path: str) -> str:
    with open(path, encoding="utf-8") as f:
        return f.read()


def _write_text(path: str, text: str) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def _parse_plan_yaml(path: str) -> Dict[str, Any]:
    """Minimal YAML parser for our flat experiment plan (no PyYAML dep)."""
    text = _read_text(path)
    plan: Dict[str, Any] = {"arms": {}}
    current_arm: Optional[str] = None
    in_arms = False
    for raw in text.splitlines():
        line = raw.rstrip()
        if not line.strip() or line.strip().startswith("#"):
            continue
        if line.startswith("version:"):
            plan["version"] = line.split(":", 1)[1].strip()
            continue
        if line.strip() == "arms:":
            plan["arms"] = {}
            in_arms = True
            continue
        if re.match(r"^[a-z_]+:", line) and not line.startswith(" "):
            key, val = line.split(":", 1)
            key = key.strip()
            if key == "arms":
                plan["arms"] = {}
                in_arms = True
            else:
                plan[key] = val.strip()
            continue
        m = re.match(r"^  ([A-Z0-9]+):\s*$", line)
        if in_arms and m:
            current_arm = m.group(1)
            plan["arms"][current_arm] = {"id": current_arm}
            continue
        if in_arms and current_arm and line.startswith("    "):
            kv = line.strip()
            if ":" not in kv:
                continue
            key, val = kv.split(":", 1)
            key = key.strip()
            val = val.strip().strip('"').strip("'")
            if val.startswith("[") and val.endswith("]"):
                inner = val[1:-1].strip()
                plan["arms"][current_arm][key] = (
                    [x.strip() for x in inner.split(",") if x.strip()] if inner else []
                )
            elif val.lower() in {"true", "false"}:
                plan["arms"][current_arm][key] = val.lower() == "true"
            else:
                plan["arms"][current_arm][key] = val
    return plan


def _ensure_tasks(limit: int, holdout: float, seed: int) -> None:
    tasks_dir = os.path.join(PROJECT, "tasks")
    mock_path = os.path.join(tasks_dir, "tasks_mock.json")
    real_path = os.path.join(tasks_dir, "tasks_real.json")
    if os.path.exists(mock_path) and os.path.exists(real_path):
        return
    argv = [
        "convert_fable_traces.py",
        "--out-dir",
        tasks_dir,
        "--limit",
        str(limit),
        "--seed",
        str(seed),
        "--holdout-fraction",
        str(holdout),
    ]
    old_argv = sys.argv
    try:
        sys.argv = argv
        rc = convert_main()
    finally:
        sys.argv = old_argv
    if rc != 0:
        raise RuntimeError("task conversion failed")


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


def _resolve_path(rel: str) -> str:
    return os.path.join(PROJECT, rel) if not os.path.isabs(rel) else rel


def _snapshot_paths(arm_id: str) -> Dict[str, str]:
    base = os.path.join(SNAPSHOTS_DIR, arm_id)
    return {
        "dir": base,
        "live_skill": os.path.join(base, "live_SKILL.md"),
        "live_memory": os.path.join(base, "live_CLAUDE.md"),
        "proposed_skill": os.path.join(base, "proposed_SKILL.md"),
        "proposed_memory": os.path.join(base, "proposed_CLAUDE.md"),
        "staging_dir": os.path.join(base, "staging_dir.txt"),
    }


def _result_path(arm_id: str) -> str:
    return os.path.join(RESULTS_DIR, f"{arm_id}.json")


def _is_completed(arm_id: str) -> bool:
    path = _result_path(arm_id)
    if not os.path.isfile(path):
        return False
    try:
        row = json.load(open(path, encoding="utf-8"))
        return row.get("status") == "completed"
    except Exception:
        return False


def _resolve_start_skill(spec: str, plan: Dict[str, Any]) -> str:
    seed_path = _resolve_path(plan.get("seed_skill", "skills/seed_SKILL.md"))
    if spec == "seed":
        return seed_path
    m = re.match(r"^arm:([A-Z0-9]+):(live|proposed)$", spec)
    if not m:
        raise ValueError(f"unknown start_skill spec: {spec!r}")
    arm_id, kind = m.group(1), m.group(2)
    snap = _snapshot_paths(arm_id)
    path = snap["live_skill"] if kind == "live" else snap["proposed_skill"]
    if not os.path.isfile(path):
        raise FileNotFoundError(
            f"start_skill {spec} requires snapshot {path}; run dependency arm first"
        )
    return path


def _reset_live(start_skill_path: str, plan: Dict[str, Any]) -> Dict[str, str]:
    live_skill = _resolve_path(plan.get("live_skill", "SKILL.md"))
    live_memory = _resolve_path(plan.get("live_memory", "CLAUDE.md"))
    _write_text(live_skill, _read_text(start_skill_path))
    if not os.path.isfile(live_memory):
        _write_text(live_memory, "")
    else:
        _write_text(live_memory, "")
    return {"live_skill": live_skill, "live_memory": live_memory}


def _probe_kingsoft(retries: int = 3, pause_s: float = 5.0) -> KingsoftOpenAIBackend:
    llm = load_llm_config()
    if not llm.get("base_url") or not llm.get("api_key"):
        raise RuntimeError("LLM config missing base_url or api_key")
    last_err = ""
    for attempt in range(1, retries + 1):
        backend = KingsoftOpenAIBackend(
            base_url=llm["base_url"], api_key=llm["api_key"], model=llm.get("model", "")
        )
        if backend._call("Reply with exactly: OK", max_tokens=16):
            return backend
        last_err = backend.last_call_error or backend.last_http_error or "empty-response"
        if attempt < retries:
            print(f"[exp] LLM probe attempt {attempt}/{retries} failed ({last_err}); retry in {pause_s}s")
            time.sleep(pause_s)
    raise RuntimeError(f"Kingsoft probe failed after {retries} tries: {last_err}")


def _run_eval_only(arm: Dict[str, Any], plan: Dict[str, Any]) -> Dict[str, Any]:
    backend_name = arm.get("backend", "kingsoft")
    if backend_name != "mock":
        _probe_kingsoft()
    _patch_backend(backend_name)

    tasks_path = _resolve_path(os.path.join("tasks", arm.get("tasks", "tasks_real.json")))
    split = arm.get("eval_split", "val")
    skill_path = _resolve_start_skill(arm.get("start_skill", "seed"), plan)

    if backend_name == "mock":
        backend = FableMockBackend()
    else:
        llm = load_llm_config()
        backend = KingsoftOpenAIBackend(
            base_url=llm["base_url"], api_key=llm["api_key"], model=llm.get("model", "")
        )

    tasks, meta = load_tasks_file(tasks_path, holdout_fraction=DEFAULT_HOLDOUT, seed=DEFAULT_SEED)
    sub = [t for t in tasks if t.split == split] or tasks
    skill = _read_text(skill_path)
    pairs = replay_batch(backend, sub, skill, "")
    hard, soft = aggregate_scores(pairs)
    mixed = select_gate_score(hard, soft, "mixed", 0.5)
    passed = sum(1 for _, r in pairs if r.hard >= 1.0)
    return {
        "run_mode": "eval_only",
        "skill_path": skill_path,
        "tasks_file": tasks_path,
        "split": split,
        "n_tasks": len(sub),
        "hard": round(hard, 4),
        "soft": round(soft, 4),
        "mixed": round(mixed, 4),
        "passed": passed,
        "pass_rate": round(passed / max(1, len(sub)), 4),
        "task_meta": meta,
    }


def _run_sleep_arm(arm: Dict[str, Any], plan: Dict[str, Any], dry_run: bool) -> Dict[str, Any]:
    arm_id = arm["id"]
    backend_name = arm.get("backend", "mock")
    tasks_file = arm.get("tasks", "tasks_mock.json")
    tasks_path = _resolve_path(os.path.join("tasks", tasks_file))

    start_skill = _resolve_start_skill(arm.get("start_skill", "seed"), plan)
    live_paths = _reset_live(start_skill, plan)

    cfg = load_config(
        invoked_project=PROJECT,
        projects="invoked",
        backend="fable-mock" if backend_name == "mock" else "kingsoft-openai",
        target_skill_path=live_paths["live_skill"],
        auto_adopt=False,
        progress=True,
        seed=DEFAULT_SEED,
        holdout_fraction=DEFAULT_HOLDOUT,
        val_fraction=DEFAULT_HOLDOUT,
        gate_mode=arm.get("gate_mode", "on"),
    )

    if backend_name != "mock":
        probe = _probe_kingsoft()
        cfg.data["model"] = probe.deployment
        cfg.data["backend"] = "kingsoft-openai"

    _patch_backend(backend_name)
    _ensure_tasks(DEFAULT_LIMIT, DEFAULT_HOLDOUT, DEFAULT_SEED)

    tasks, meta = load_tasks_file(tasks_path, holdout_fraction=DEFAULT_HOLDOUT, seed=DEFAULT_SEED)
    n_train = len([t for t in tasks if t.split == "train"])
    n_val = len([t for t in tasks if t.split == "val"])

    t0 = time.time()
    outcome = run_sleep_cycle(cfg, seed_tasks=tasks, dry_run=dry_run)
    elapsed_s = round(time.time() - t0, 1)
    rep = outcome.report

    adopted = False
    adopted_paths: List[str] = []
    if (
        not dry_run
        and arm.get("adopt", False)
        and outcome.staging_dir
        and rep.accepted
    ):
        adopted_paths = adopt_staging(outcome.staging_dir)
        adopted = bool(adopted_paths)

    snap = _snapshot_paths(arm_id)
    os.makedirs(snap["dir"], exist_ok=True)
    shutil.copy2(live_paths["live_skill"], snap["live_skill"])
    shutil.copy2(live_paths["live_memory"], snap["live_memory"])
    if outcome.staging_dir:
        _write_text(snap["staging_dir"], outcome.staging_dir)
        prop_skill = os.path.join(outcome.staging_dir, "proposed_SKILL.md")
        prop_mem = os.path.join(outcome.staging_dir, "proposed_CLAUDE.md")
        if os.path.isfile(prop_skill):
            shutil.copy2(prop_skill, snap["proposed_skill"])
        if os.path.isfile(prop_mem):
            shutil.copy2(prop_mem, snap["proposed_memory"])

    return {
        "run_mode": "sleep",
        "arm_id": arm_id,
        "label": arm.get("label", arm_id),
        "start_skill": start_skill,
        "live_skill_after": live_paths["live_skill"],
        "backend": backend_name,
        "tasks_file": tasks_path,
        "gate_mode": arm.get("gate_mode", "on"),
        "adopt_requested": bool(arm.get("adopt", False)),
        "adopted": adopted,
        "adopted_paths": adopted_paths,
        "n_tasks": rep.n_tasks,
        "n_train": n_train,
        "n_val": n_val,
        "baseline_score": rep.baseline_score,
        "candidate_score": rep.candidate_score,
        "lift": round(rep.candidate_score - rep.baseline_score, 4),
        "accepted": rep.accepted,
        "gate_action": rep.gate_action,
        "tokens_used": rep.tokens_used,
        "staging_dir": outcome.staging_dir,
        "snapshot_dir": snap["dir"],
        "elapsed_s": elapsed_s,
        "dry_run": dry_run,
        "task_meta": meta,
    }


def run_arm(
    arm_id: str,
    plan: Dict[str, Any],
    *,
    dry_run: bool = False,
    force: bool = False,
) -> Dict[str, Any]:
    arms = plan.get("arms", {})
    if arm_id not in arms:
        raise KeyError(f"unknown arm {arm_id}; valid: {', '.join(sorted(arms))}")

    if not force and _is_completed(arm_id):
        print(f"[exp] {arm_id} already completed — skip (use --force to rerun)")
        return json.load(open(_result_path(arm_id), encoding="utf-8"))

    arm = arms[arm_id]
    arm = {**arm, "id": arm_id}

    for dep in arm.get("depends_on", []):
        if not _is_completed(dep) and not dry_run:
            raise RuntimeError(f"{arm_id} depends on {dep}, which is not completed yet")

    print(f"\n[exp] ── {arm_id} ({arm.get('label', '')}) ──")
    print(f"[exp] {arm.get('description', '')}")

    if arm.get("run_mode") == "eval_only":
        payload = _run_eval_only(arm, plan)
    else:
        payload = _run_sleep_arm(arm, plan, dry_run)

    result = {
        "status": "completed" if not dry_run else "dry_run",
        "arm_id": arm_id,
        "label": arm.get("label", arm_id),
        "description": arm.get("description", ""),
        "hypothesis": arm.get("hypothesis", ""),
        "depends_on": arm.get("depends_on", []),
        "finished_at": datetime.now().isoformat(timespec="seconds"),
        **payload,
    }

    os.makedirs(RESULTS_DIR, exist_ok=True)
    with open(_result_path(arm_id), "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)

    if result.get("run_mode") == "sleep":
        print(
            f"[exp] gate {result['baseline_score']:.3f} → {result['candidate_score']:.3f} "
            f"({result['gate_action']}) adopt={result.get('adopted')}"
        )
    else:
        print(f"[exp] eval mixed={result['mixed']:.3f} pass={result['passed']}/{result['n_tasks']}")
    print(f"[exp] wrote {_result_path(arm_id)}")
    return result


def print_experiment_table(plan: Dict[str, Any]) -> None:
    arms = plan.get("arms", {})
    print("\nSkillOpt-Sleep Fable — Controlled Experiment Plan\n")
    print(
        "| Arm | Label | Start skill | Backend | Tasks | Gate | Adopt | Depends | Purpose |"
    )
    print("|-----|-------|-------------|---------|-------|------|-------|---------|---------|")
    for arm_id in sorted(arms.keys(), key=lambda x: (len(x), x)):
        a = arms[arm_id]
        adopt = "yes" if a.get("adopt") else "no"
        if a.get("run_mode") == "eval_only":
            adopt = "n/a"
        deps = ", ".join(a.get("depends_on", [])) or "—"
        purpose = (a.get("description") or "")[:60]
        print(
            f"| {arm_id} | {a.get('label', '')} | {a.get('start_skill', 'seed')} | "
            f"{a.get('backend', '—')} | {a.get('tasks', '—')} | "
            f"{a.get('gate_mode', '—')} | {adopt} | {deps} | {purpose} |"
        )

    print("\nTracks:")
    for name, ids in TRACKS.items():
        print(f"  --track {name}: {' → '.join(ids)}")

    print("\nScore semantics:")
    print("  • In-arm baseline → candidate: live-at-start vs proposed on val (gate)")
    print("  • R8 eval_only: frozen seed on val (external baseline anchor)")
    print("  • After all arms: run compare_sleep_runs.py --eval for cross-arm seed vs v1")


def _expand_arm_list(args, plan: Dict[str, Any]) -> List[str]:
    if args.all:
        return list(plan["arms"].keys())
    if args.track:
        key = args.track.lower()
        if key not in TRACKS:
            raise SystemExit(f"unknown track {args.track}; choose from {list(TRACKS)}")
        return TRACKS[key]
    if args.arm:
        return args.arm
    raise SystemExit("specify --arm, --track, or --all")


def main() -> int:
    ap = argparse.ArgumentParser(description="Run SkillOpt-Sleep controlled experiment")
    ap.add_argument("--list", action="store_true", help="print experiment table and exit")
    ap.add_argument("--arm", nargs="+", metavar="R1", help="run specific arm(s)")
    ap.add_argument("--track", choices=list(TRACKS.keys()), help="run a predefined track")
    ap.add_argument("--all", action="store_true", help="run all arms in plan order")
    ap.add_argument("--skip-completed", action="store_true", help="skip arms with results")
    ap.add_argument("--force", action="store_true", help="rerun even if result exists")
    ap.add_argument("--continue-on-error", action="store_true", help="keep going after a failed arm")
    ap.add_argument("--dry-run", action="store_true", help="sleep cycle without adopt/save")
    args = ap.parse_args()

    if not os.path.isfile(PLAN_PATH):
        print(f"Missing plan: {PLAN_PATH}", file=sys.stderr)
        return 1

    plan = _parse_plan_yaml(PLAN_PATH)

    if args.list:
        print_experiment_table(plan)
        return 0

    arm_ids = _expand_arm_list(args, plan)
    # Topological order for --all
    if args.all:
        ordered = []
        seen = set()
        def visit(aid):
            if aid in seen:
                return
            for d in plan["arms"].get(aid, {}).get("depends_on", []):
                visit(d)
            seen.add(aid)
            ordered.append(aid)
        for aid in arm_ids:
            visit(aid)
        arm_ids = ordered

    rc = 0
    for arm_id in arm_ids:
        if args.skip_completed and _is_completed(arm_id) and not args.force:
            print(f"[exp] skip completed {arm_id}")
            continue
        try:
            run_arm(arm_id, plan, dry_run=args.dry_run, force=args.force)
        except Exception as exc:
            print(f"[exp] FAILED {arm_id}: {exc}", file=sys.stderr)
            rc = 1
            if not args.arm and not getattr(args, "continue_on_error", False):
                break
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
