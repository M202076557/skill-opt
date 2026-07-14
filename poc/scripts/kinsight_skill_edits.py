"""Apply Kinsight SKILL.md edits: body-line replace + learned OVERRIDE rules."""
from __future__ import annotations

import re
from typing import List, Tuple

from skillopt_sleep.memory import (
    LEARNED_END,
    LEARNED_START,
    _norm,
    current_learned_lines,
    set_learned,
)
from skillopt_sleep.types import EditRecord


def _split_frontmatter(doc: str) -> Tuple[str, str]:
    text = doc or ""
    if not text.lstrip().startswith("---"):
        return "", text
    m = re.match(r"^---\s*\n.*?\n---\s*\n?", text, re.DOTALL)
    if not m:
        return "", text
    return m.group(0), text[m.end() :]


def _body_lines(body: str) -> List[str]:
    return body.splitlines()


def _join_body(lines: List[str]) -> str:
    return "\n".join(lines).rstrip("\n") + ("\n" if lines else "")


def _replace_body_line(body: str, anchor: str, replacement: str) -> Tuple[str, bool]:
    if not anchor.strip():
        return body, False
    lines = _body_lines(body)
    anchor_n = _norm(anchor)
    changed = False
    out: List[str] = []
    for line in lines:
        if not changed and anchor_n in _norm(line):
            out.append(replacement.strip())
            changed = True
        else:
            out.append(line)
    return _join_body(out), changed


def apply_kinsight_skill_edits(doc: str, edits: List[EditRecord]) -> Tuple[str, List[EditRecord]]:
    """Replace conflicting body lines when anchor matches; append rest to learned block."""
    if not edits:
        return doc, []
    fm, body = _split_frontmatter(doc)
    learned = current_learned_lines(doc)
    norm_learned = {_norm(x) for x in learned}
    applied: List[EditRecord] = []

    for e in edits:
        content = (e.content or "").strip()
        if not content:
            continue
        op = (e.op or "add").lower()
        anchor = (e.anchor or "").strip()
        body_changed = False
        if op in {"replace", "delete"} and anchor:
            if op == "delete":
                new_body, body_changed = _replace_body_line(body, anchor, "")
                if body_changed:
                    lines = [ln for ln in _body_lines(new_body) if ln.strip()]
                    body = _join_body(lines)
            else:
                new_body, body_changed = _replace_body_line(body, anchor, content)
                if body_changed:
                    body = new_body
            if body_changed:
                applied.append(e)
                continue
        elif anchor and op == "add":
            new_body, body_changed = _replace_body_line(body, anchor, content)
            if body_changed:
                body = new_body
                applied.append(e)
                continue
        # learned OVERRIDE bullet
        if _norm(content) in norm_learned:
            continue
        learned.append(content)
        norm_learned.add(_norm(content))
        applied.append(e)

    if not applied:
        return doc, []
    partial = fm + body
    if not learned:
        # body-only replace: strip any stale learned scaffold
        if LEARNED_START in partial:
            s = partial.find(LEARNED_START)
            e = partial.find(LEARNED_END, s)
            if s != -1 and e != -1:
                partial = (partial[:s] + partial[e + len(LEARNED_END) :]).rstrip() + "\n"
        return partial, applied
    if LEARNED_START in partial:
        # rebuild learned region
        base = partial
        s = base.find(LEARNED_START)
        e = base.find(LEARNED_END, s)
        if s != -1 and e != -1:
            base = base[:s] + base[e + len(LEARNED_END) :]
        partial = base.rstrip()
    return set_learned(partial, learned), applied


def patch_apply_edits_for_kinsight() -> None:
    """Monkey-patch Sleep apply_edits to use Kinsight skill body replace."""
    import skillopt_sleep.consolidate as consolidate_mod
    import skillopt_sleep.memory as memory_mod

    if getattr(memory_mod, "_kinsight_patched", False):
        return
    _orig = memory_mod.apply_edits

    def apply_edits(doc: str, edits: List[EditRecord]) -> Tuple[str, List[EditRecord]]:
        if doc.lstrip().startswith("---") and "skillopt-" in doc:
            return apply_kinsight_skill_edits(doc, edits)
        return _orig(doc, edits)

    memory_mod.apply_edits = apply_edits
    consolidate_mod.apply_edits = apply_edits
    memory_mod._kinsight_patched = True
