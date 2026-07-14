# SkillOpt-Sleep Fable PoC — comparison report

## Skill origin (what the scores mean)

| Concept | In this PoC | Production analogy |
|---------|-------------|-------------------|
| **Seed skill** | Hand-written `skills/seed_SKILL.md` (user-provided starting playbook) | User upload or template skill v0 |
| **skill_v1** | `proposed_SKILL.md` after a Sleep night passes the gate | Draft version from offline optimizer |
| **Live skill** | `fable-poc/SKILL.md` after explicit `adopt` | Published / active skill bundle |

**In-night `baseline → candidate`:** replay **live skill at night start** vs **that night's proposal** on the **val (held-out) slice**. Not seed vs v1 unless the night started from seed and you compare externally.

## Per-night gate results (from staging)

| Label | Night | Backend | Tasks | Baseline | Candidate | Lift | Gate | Skill edits | Adopted? |
|-------|-------|---------|-------|----------|-----------|------|------|-------------|----------|
| night1-mock-seed | 1 | fable-mock | 40 | 0.375 | 0.857 | +0.482 | accept_new_best | 3 | no |
| night2-kingsoft-seed | 2 | kingsoft-openai | 14 | 0.011 | 0.432 | +0.421 | accept_new_best | 1 | yes |
| night3-kingsoft-seed-no-adopt | 3 | kingsoft-openai | 14 | 0.004 | 0.514 | +0.511 | accept_new_best | 1 | no |
| night4-kingsoft-after-night2-adopt | 4 | kingsoft-openai | 14 | 0.154 | 0.371 | +0.218 | accept_new_best | 4 | no |

## External eval (same backend=kingsoft, split=val)

Fixed task set; frozen skill files replayed independently.

| Skill variant | Hard | Soft | Mixed | Pass rate |
|---------------|------|------|-------|-----------|
| seed | 0.000 | 0.064 | 0.032 | 0.0% (0/14) |
| night2_proposed | 0.071 | 0.171 | 0.121 | 7.1% (1/14) |
| night4_proposed | 0.357 | 0.357 | 0.357 | 35.7% (5/14) |
| live_adopted | 0.071 | 0.171 | 0.121 | 7.1% (1/14) |

**Lift vs seed (mixed score):**
- night2_proposed: +0.089
- night4_proposed: +0.325
- live_adopted: +0.089

## How to read this

1. **Gate lift** proves the optimizer found edits that help on the val slice *for that night's starting skill*.
2. **External eval** is the fair **seed vs skill_v1** check: same tasks, same judge, same backend.
3. **Adopt** copies `proposed_*` → live `SKILL.md`; it does not move files into `backup/` (backup holds the *previous* live).
4. Kingsoft nights used `--max-tasks 14` which equals the val count — reflect and gate shared the same 14 tasks. For stricter science, rerun with full 40 tasks (26 train + 14 val).

## Recommended controlled protocol

```text
seed (user skill v0)
  → Sleep night on train split → proposed v1
  → gate: baseline(live on val) vs candidate(proposed on val)
  → user adopt → live = v1
  → external eval: score seed and v1 on frozen val (and ideally disjoint test)
```
