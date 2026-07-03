# Spec: Opus-first orchestration (v0.2.0)

**Date:** 2026-07-02
**Context:** Fable leaves Claude subscriptions ~2026-07-07. Most users will orchestrate on Opus 4.8. The plugin currently hard-depends on Fable in one place (branch-reviewer agent) and assumes it in prose (README prerequisite, implement skill, branch-review template). The judgment the design silently delegated to Fable — adjudicating reviewer findings, re-checking fix commits — must become explicit instructions.

## Goal

The plugin works fully, with no broken defaults and no stale prose, on an Opus 4.8 orchestrating session — while mechanizing as much of the departed top-tier judgment as instructions can carry.

## Requirements

1. **Branch reviewer inherits the session model at xhigh.** *(Amended 2026-07-02, user decision: Fable-first.)* `agents/branch-reviewer.md` frontmatter becomes `model: inherit`, `effort: xhigh`. Combined with req. 2 this is Fable-first in behavior: a Fable session gets a Fable branch review, an Opus session gets Opus xhigh, and no user gets a hard-failing dispatch. Its body no longer claims a specific tier. One README note explains pinning `model:` (and `effort:` if needed) to a specific model for users who want the review on a stronger model than their session.
2. **Fable first, no hard requirement.** The governing principle, stated wherever a model prerequisite appears: *run the orchestrating session on the strongest model available to you — Fable if you have it — at high effort; Opus 4.8 is the expected default once Fable leaves subscriptions.* The README's Prerequisite section is rewritten to this.
3. **Adjudication rubric.** The implement skill's adjudicate step carries explicit rules replacing model instinct: a finding proven by executable evidence → accept; a finding contradicting the plan's text → the user decides; a stylistic finding → the codebase's existing convention governs; no finding is accepted or dismissed without its evidence.
4. **Mandatory fix re-check.** After any fix commit and before re-dispatching a reviewer (or closing a fix wave): the orchestrator reads the fix diff itself; for every command or instruction the fix changed, names the input classes it must survive (new/untracked files, paths with spaces, empty sets, re-runs, Windows); and live-tests the riskiest one. Evidence precedes re-review.
5. **Implementer self-checks.** Both implementer agents gain: (a) the input-classes heuristic — for every command or instruction you prescribe, name the input classes it must survive; (b) a self-diff-read — before writing the report, re-read your complete diff as a reviewer would, checking what changed semantically against what the brief asked.
6. **Debug skill.** New fifth skill `skills/debug/SKILL.md` (≤ 80 lines): systematic debugging for when a test fails unexpectedly or a bug resists the first fix — state a falsifiable hypothesis before editing; trace the failure to its origin rather than patching the symptom site; change one variable at a time; verify red-green; after three failed fix attempts, stop and question the architecture or escalate. Wired in: both implementer contracts reference it on unexpected test failure; README's flow table gains its row.
7. **Version 0.2.0** in `plugin.json` and `marketplace.json`.
8. **Dispatch titles carry model and effort.** *(Added 2026-07-02, user request.)* The implement skill instructs the orchestrator to put the executing model and effort in every dispatch's short description so the session's agent list is auditable at a glance: implementers `[<model>·<effort>] Task N: <name>`, reviewers `[review <model>·<effort>] Task N`, fix waves `[fix <model>·<effort>]`. Model/effort come from the dispatched agent definition (or `inherit` when that is the definition's value).

## Non-requirements

- PLAN.md is the v1 historical record; implementation tasks do not edit it (the orchestrator appends a v0.2 amendment note separately).
- No change to per-task reviewer, implementer-lite tiering, template placeholders, or the Codex Phase-2 seam.
- No attempt to conditionally select models in frontmatter (not supported by the harness); static defaults + the doc note are the mechanism.

## Accepted trade-off

With orchestrator, implementers, and reviewers all Opus, builder/checker model diversity disappears. The compensation is fresh context per role, the rubric (req. 3), the fix re-check (req. 4), implementer self-checks (req. 5), and xhigh on the one review that runs once. The floor rises; the novel-failure ceiling is honestly lower than with a Mythos-class reviewer.
