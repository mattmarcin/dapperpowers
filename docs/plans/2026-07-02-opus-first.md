# Opus-first orchestration (v0.2.0) — Implementation Plan

**Goal:** the plugin runs fully on an Opus 4.8 orchestrating session with no broken defaults, mechanizing the judgment previously delegated to Fable.
**Architecture:** text-only changes across agent frontmatter/bodies, two skills, README, manifests; plus one new skill (debug). Three tasks, sequential (Tasks 2 and 3 both touch the implementer agents; Task 1 and 2 both touch the implement skill).
**Tech Stack:** Claude Code plugin markdown + JSON manifests.
**Spec:** docs/specs/2026-07-02-opus-first.md

## Global Constraints

- Line budgets: skills ≤ 200 lines each (debug ≤ 80), agent definitions ≤ 60 each, templates ≤ 80 each.
- Imperative voice, density over completeness; no shell scripts; commands Windows-safe.
- Conventional commits, staged and committed by explicit path only.
- Do NOT edit PLAN.md.
- The phrase for model prerequisites, verbatim where one appears: "the strongest model available to you, run at high effort; Opus 4.8 is the expected default."
- After all tasks: `grep -ri fable` over skills/, agents/, README.md yields exactly one match (the README stronger-tier note).

### Task 1: Opus-first model policy
**Agent:** implementer
**Files:** modify `agents/branch-reviewer.md`, `skills/implement/SKILL.md`, `skills/implement/branch-review-brief.md`, `README.md`, `.claude-plugin/plugin.json`, `.claude-plugin/marketplace.json`
**Interfaces:** Consumes: nothing / Produces: the README "Orchestrator" section wording and the one allowed `fable` mention (stronger-tier note) that Tasks 2–3 must not duplicate or contradict.
**Acceptance criteria:**
1. `agents/branch-reviewer.md` frontmatter: `model: opus`, `effort: xhigh`; body describes the role without claiming a specific model tier.
2. README Prerequisite section replaced by orchestrator guidance per spec req. 2, including the single stronger-tier note (the only `fable` mention in skills/, agents/, README.md).
3. `skills/implement/SKILL.md` and `branch-review-brief.md` no longer say Fable; the branch review is described as the strongest-available review at xhigh.
4. Both manifests read version `0.2.0` and parse as valid JSON.
**Tests to cover:** n/a (docs); verification is by command.
**Verify with:** `grep -rin fable skills/ agents/ README.md` → exactly 1 match (README note); `python -c "import json; [json.load(open(p)) for p in ['.claude-plugin/plugin.json','.claude-plugin/marketplace.json']]"` → no error; `grep -n "0.2.0" .claude-plugin/*.json` → 2+ matches.
- [ ] implemented, reviewed, complete

### Task 2: Judgment hardening
**Agent:** implementer
**Files:** modify `skills/implement/SKILL.md`, `agents/implementer.md`, `agents/implementer-lite.md`
**Interfaces:** Consumes: Task 1's edited `skills/implement/SKILL.md` / Produces: the implementer-contract wording Task 3 extends (both agent files' numbered contract steps).
**Acceptance criteria:**
1. The adjudicate step (per-task loop step 5) contains the four-rule rubric from spec req. 3, verbatim in substance.
2. A fix re-check requirement exists per spec req. 4 — orchestrator reads the fix diff, names input classes for changed commands/instructions, live-tests the riskiest, before any re-review or fix-wave close — stated once, positioned to govern both per-task fixes (step 6) and the branch-review fix wave.
3. Both implementer agents carry the input-classes heuristic and the self-diff-read-before-report step (spec req. 5).
4. Budgets hold: `skills/implement/SKILL.md` ≤ 200; each agent ≤ 60.
**Tests to cover:** n/a (docs).
**Verify with:** `wc -l skills/implement/SKILL.md agents/implementer.md agents/implementer-lite.md` → within budgets; grep for "input classes" in both agent files → 2 matches.
- [ ] implemented, reviewed, complete

### Task 3: debug skill
**Agent:** implementer
**Files:** create `skills/debug/SKILL.md`; modify `agents/implementer.md`, `agents/implementer-lite.md`, `README.md`
**Interfaces:** Consumes: Task 2's edited agent contract steps (append the debug reference without disturbing them); Task 1's README flow table / Produces: `/dapperpowers:debug` skill name.
**Acceptance criteria:**
1. `skills/debug/SKILL.md` ≤ 80 lines with frontmatter (`name: debug`; description triggering on unexpected test failures, bugs resisting a first fix, regressions) and body covering all five elements of spec req. 6: falsifiable hypothesis before edit; trace to origin not symptom; one variable at a time; red-green verification; three-failed-attempts escalation.
2. Both implementer agents reference the debug discipline on unexpected test failure, within their ≤ 60-line budgets.
3. README flow table gains the `/dapperpowers:debug` row.
**Tests to cover:** n/a (docs).
**Verify with:** `wc -l skills/debug/SKILL.md` ≤ 80; `grep -l debug agents/*.md` → both implementer files; `grep -c dapperpowers:debug README.md` ≥ 1.
- [ ] implemented, reviewed, complete
