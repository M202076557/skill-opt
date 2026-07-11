"""Load Kingsoft / KSCC OpenAI-compatible settings for Sleep PoC.

Priority:
  1. env: KINGSOFT_API_KEY, KINGSOFT_BASE_URL, KINGSOFT_MODEL
  2. poc/config/kingsoft.yaml
  3. mcp-ai-server/configs/config.yaml (kingsoft section)
  4. ~/.claude/settings.json (BASE_API + token) — legacy KSCC
"""
from __future__ import annotations

import json
import os
import re
from typing import Any, Dict, Optional


def _read_text(path: str) -> str:
    with open(path, encoding="utf-8") as f:
        return f.read()


def _parse_simple_yaml_block(text: str, section: str) -> Dict[str, str]:
    """Minimal YAML parser for flat kingsoft section (no PyYAML dep)."""
    lines = text.splitlines()
    in_section = False
    indent = 0
    out: Dict[str, str] = {}
    for line in lines:
        if not in_section:
            if re.match(rf"^\s*{re.escape(section)}:\s*$", line):
                in_section = True
                indent = len(line) - len(line.lstrip()) + 2
            continue
        if line.strip() and not line.startswith(" " * indent) and not line.startswith("\t"):
            break
        m = re.match(rf"^\s{{0,{indent}}}([a-zA-Z0-9_]+):\s*(.+?)\s*$", line)
        if not m:
            continue
        key, raw = m.group(1), m.group(2).strip()
        if "#" in raw:
            raw = raw.split("#", 1)[0].strip()
        if raw.startswith('"') and raw.endswith('"'):
            raw = raw[1:-1]
        elif raw.startswith("'") and raw.endswith("'"):
            raw = raw[1:-1]
        out[key] = raw
    return out


def load_mcp_ai_server_kingsoft(path: str) -> Dict[str, str]:
    text = _read_text(path)
    block = _parse_simple_yaml_block(text, "kingsoft")
    models_raw = ""
    # grab first model under models:
    mm = re.search(r"models:\s*\n\s*-\s*\"?([^\"\n]+)\"?", text[text.find("kingsoft:"):])
    if mm:
        models_raw = mm.group(1).strip()
    return {
        "base_url": block.get("base_url", "").rstrip("/"),
        "api_key": block.get("api_key", ""),
        "model": models_raw or block.get("model", "deepseek-v3.1"),
        "enabled": block.get("enabled", "true"),
    }


def load_kingsoft_yaml(path: str) -> Dict[str, str]:
    block = _parse_simple_yaml_block(_read_text(path), "kingsoft") or _parse_flat_yaml(_read_text(path))
    mcp_ref = block.get("mcp_ai_server_config", "")
    if mcp_ref and os.path.exists(os.path.expanduser(mcp_ref)):
        return load_mcp_ai_server_kingsoft(os.path.expanduser(mcp_ref))
    model = block.get("model", "")
    if not model:
        text = _read_text(path)
        mm = re.search(r"model:\s*\"?([^\"\n]+)\"?", text)
        model = mm.group(1).strip() if mm else "deepseek-v3.1"
    base = block.get("base_url", "").rstrip("/")
    if base and not base.endswith("/v1"):
        base += "/v1"
    return {
        "base_url": base,
        "api_key": block.get("api_key", ""),
        "model": model,
        "enabled": block.get("enabled", "true"),
    }


def _parse_flat_yaml(text: str) -> Dict[str, str]:
    out: Dict[str, str] = {}
    for line in text.splitlines():
        m = re.match(r"^([a-zA-Z0-9_]+):\s*(.+?)\s*$", line.strip())
        if m:
            val = m.group(2).strip().strip('"').strip("'")
            if "#" in val:
                val = val.split("#", 1)[0].strip()
            out[m.group(1)] = val
    return out


def load_claude_settings(path: Optional[str] = None) -> Dict[str, str]:
    path = path or os.path.expanduser("~/.claude/settings.json")
    settings = json.load(open(path, encoding="utf-8"))
    env = settings.get("env") or {}
    token = env.get("KSCC_AUTH_TOKEN") or env.get("ANTHROPIC_AUTH_TOKEN") or ""
    base = str(settings.get("BASE_API") or "").rstrip("/")
    if base and not base.endswith("/v1"):
        base += "/v1"
    return {
        "base_url": base,
        "api_key": token,
        "model": str(settings.get("ksccModel") or settings.get("model") or "glm-5"),
        "enabled": "true" if base and token else "false",
        "source": "claude_settings",
    }


def load_llm_config() -> Dict[str, Any]:
    """Resolve the best available OpenAI-compatible LLM config."""
    env_cfg = {
        "base_url": os.environ.get("KINGSOFT_BASE_URL", "").rstrip("/"),
        "api_key": os.environ.get("KINGSOFT_API_KEY", "") or os.environ.get("OPENAI_API_KEY", ""),
        "model": os.environ.get("KINGSOFT_MODEL", ""),
        "enabled": "true" if os.environ.get("KINGSOFT_API_KEY") or os.environ.get("OPENAI_API_KEY") else "false",
        "source": "env",
    }
    if env_cfg["base_url"] and not env_cfg["base_url"].endswith("/v1"):
        env_cfg["base_url"] += "/v1"
    if env_cfg.get("api_key") and env_cfg.get("base_url"):
        return env_cfg

    poc_yaml = os.path.join(os.path.dirname(__file__), "..", "config", "kingsoft.yaml")
    if os.path.exists(poc_yaml):
        cfg = load_kingsoft_yaml(poc_yaml)
        cfg["source"] = "poc/config/kingsoft.yaml"
        if cfg.get("api_key") and cfg.get("base_url"):
            return cfg

    mcp_yaml = os.path.expanduser("~/Desktop/study/mcp-ai-server/configs/config.yaml")
    if os.path.exists(mcp_yaml):
        cfg = load_mcp_ai_server_kingsoft(mcp_yaml)
        cfg["source"] = mcp_yaml
        if cfg.get("api_key") and cfg.get("base_url"):
            return cfg

    cfg = load_claude_settings()
    return cfg
