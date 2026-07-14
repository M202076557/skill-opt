"""Load Kinsight API settings for agent replay."""
from __future__ import annotations

import json
import os
import re
from typing import Any, Dict


def _read_text(path: str) -> str:
    with open(path, encoding="utf-8") as f:
        return f.read()


def _parse_flat_yaml(text: str) -> Dict[str, str]:
    out: Dict[str, str] = {}
    for line in text.splitlines():
        m = re.match(r"^([a-zA-Z0-9_]+):\s*(.+?)\s*$", line.strip())
        if not m:
            continue
        val = m.group(2).strip().strip('"').strip("'")
        if "#" in val:
            val = val.split("#", 1)[0].strip()
        out[m.group(1)] = val
    return out


def load_kinsight_yaml(path: str) -> Dict[str, Any]:
    block = _parse_flat_yaml(_read_text(path))
    verify = str(block.get("verify_ssl", "false")).lower() in {"1", "true", "yes"}
    inject = str(block.get("inject_skill_in_message", "true")).lower() in {"1", "true", "yes"}
    timeout = int(block.get("request_timeout_seconds", "300") or "300")
    prefix = block.get("api_prefix", "/api/v1/kinsight-server").rstrip("/")
    if not prefix.startswith("/"):
        prefix = "/" + prefix
    return {
        "base_url": block.get("base_url", "").rstrip("/"),
        "api_prefix": prefix,
        "user_id": block.get("user_id", ""),
        "auth_token": block.get("auth_token", ""),
        "verify_ssl": verify,
        "inject_skill_in_message": inject,
        "request_timeout_seconds": timeout,
        "bootstrap_summary": block.get("bootstrap_summary", ""),
        "source": path,
    }


def load_bootstrap_summary(path: str) -> Dict[str, Any]:
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def load_kinsight_config() -> Dict[str, Any]:
    """Resolve Kinsight API config (env overrides yaml)."""
    cfg: Dict[str, Any] = {
        "base_url": os.environ.get("KINSIGHT_BASE_URL", "").rstrip("/"),
        "api_prefix": os.environ.get("KINSIGHT_API_PREFIX", "/api/v1/kinsight-server").rstrip("/"),
        "user_id": os.environ.get("KINSIGHT_USER_ID", ""),
        "auth_token": os.environ.get("KINSIGHT_AUTH_TOKEN", "").strip(),
        "verify_ssl": os.environ.get("KINSIGHT_VERIFY_SSL", "false").lower() in {"1", "true", "yes"},
        "inject_skill_in_message": os.environ.get("KINSIGHT_INJECT_SKILL", "true").lower()
        not in {"0", "false", "no"},
        "request_timeout_seconds": int(os.environ.get("KINSIGHT_TIMEOUT", "300") or "300"),
        "bootstrap_summary": os.environ.get("KINSIGHT_BOOTSTRAP_SUMMARY", ""),
        "source": "env",
    }
    if cfg["base_url"] and cfg["user_id"] and cfg["auth_token"]:
        return cfg

    yaml_path = os.path.join(os.path.dirname(__file__), "..", "config", "kinsight.yaml")
    if os.path.exists(yaml_path):
        file_cfg = load_kinsight_yaml(yaml_path)
        for key, val in file_cfg.items():
            if key == "source":
                continue
            if not cfg.get(key) and val:
                cfg[key] = val
        cfg["source"] = file_cfg.get("source", yaml_path)
        if os.environ.get("KINSIGHT_AUTH_TOKEN"):
            cfg["auth_token"] = os.environ["KINSIGHT_AUTH_TOKEN"].strip()
        if os.environ.get("KINSIGHT_USER_ID"):
            cfg["user_id"] = os.environ["KINSIGHT_USER_ID"]
        return cfg

    return cfg
