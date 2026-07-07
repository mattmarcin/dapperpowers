# Spec: Fable-as-oracle, metered-Fable adaptation (v0.4.0)

**Date:** 2026-07-04
**Context:** Fable leaves the Claude subscription ~2026-07-07 and becomes metered extra-usage (expensive per token; cost dominated by cache-read on accumulating context).
The opus-first work (v0.2.0) already made Opus the default orchestrator, but the plugin's prose still tells the user to "run the orchestrating session on the strongest model - Fable if you have it," which now means burning metered Fable tokens across the whole recurring loop.
Empirical measurement (subagent tokens bill to the subagent's model; a Fable-orchestrated build spent ~$559 of cache-read on its accumulating context) and a three-model design review (Opus, Fable, Codex) converged on the same conclusion: Fable should be a stateless oracle invoked at a few bounded high-leverage points, never the loop-holder.
This spec adapts the plugin to that reality with no dependency on Codex.
Codex integration is a separate, later phase and is out of scope here.

## Goal

dapperpowers treats Fable (or the strongest metered model available) as a stateless oracle invoked only at bounded, high-leverage points with a pre-compiled dossier and near-zero tool calls, keeps the recurring orchestration loop on subscription-included Opus, and gains an escalation valve, Fable cost discipline, a quota fallback, and light routing instrumentation - all Claude-only.

## Requirements

1. **Orchestrator reframe: Opus holds the loop, Fable is an oracle.**
The README "Orchestrator" section and the implement skill are rewritten so the recurring session (orchestration, adjudication, fix re-checks) runs on subscription-included Opus by default.
Fable is no longer positioned as the whole-session model; it is invoked as bounded one-shot oracle passes.
State the metered reality explicitly so the guidance is legible: carrying the loop on Fable pays cache-read on a growing context every turn.

2. **Named Fable oracle points, each fed a compiled dossier.**
Define the exact points where Fable (or strongest-available) is invoked as a one-shot judging a pre-assembled dossier, doing near-zero tool calls: (a) an optional spec-critique gate at the end of brainstorm, (b) plan review / genuine architecture forks in plan, (c) the escalation arbiter (req. 3), and (d) the final whole-branch review.
The rule the design turns on: the orchestrator gathers, Fable judges.
Fable never explores the filesystem in these passes; exploration on a metered model re-reads its context on every tool round-trip.

3. **Escalation valve.**
Add a bounded escalation to the strongest-available model (Fable if present, else the session model at xhigh), fired only on objective triggers, never on vibes: an implementer returns BLOCKED twice on the same task, a reviewer and implementer deadlock on spec interpretation, or the debug skill hits its three-strikes state.
It receives a distilled dossier (the failure history or the two opposing positions plus evidence), returns a decision artifact, and exits.
Wire the triggers into the implement skill's escalation handling and reference it from the debug skill's three-strikes step.

4. **Fable cost discipline.**
Cluster temporally-adjacent Fable passes into one session so the second reads the first at cache-read price instead of reloading cold; accept cold loads across phase boundaries.
Constrain every oracle and branch-review input surface to the compiled dossier (diff + plan + spec + named findings), with no speculative full-file exploration.
Recommend a stable-prefix + per-question-suffix prompt shape for any clustered passes.

5. **Bounded dossier compilation.**
Every oracle and reviewer dispatch is a dossier the orchestrator (or a cheap Sonnet subagent) compiles under a hard size ceiling checked before dispatch (target ~50k tokens): the question, the acceptance criteria, curated file:line excerpts, prior failed attempts reduced to their falsified hypotheses, and the constraints.
This extends the existing file-handoff discipline; it does not replace it.

6. **Quota fallback.**
Add an optional `Fallback:` field to a task's Agent tier (for this phase: `fable` -> `opus`) and orchestrator logic to reroute when Fable extra-usage is unavailable or exhausted, so a run never stalls at the point of maximum sunk cost.
Pin the branch reviewer's model with a fallback chain (strongest-available -> Opus xhigh) and constrain its input per req. 4.

7. **Light routing instrumentation.**
The implement skill records, per task, into the committed ledger: the agent tier used, both reviewer verdicts, the fix-round count, and per-model token totals when available.
This makes future routing and escalation-threshold decisions measurable and feeds the existing evals harness rather than duplicating it.

8. **Version and prose sync.**
Fix the stale README "Status: v0.2.0" line and update the orchestrator and flow prose to the oracle model.
Bump `version` to 0.4.0 in `plugin.json` and `marketplace.json`.

## Non-requirements

- Any Codex integration: the reserved `codex` Agent tier and its contract adapter, backend routing to Codex, Codex cross-family review, the Codex pre-Fable disagreement filter, and Codex write-mode / permission detection all stay deferred; the `codex` seam remains reserved and unbuilt.
- Reviewer cross-family pairing (reviewer family != implementer family): it requires a non-Claude family, so it waits for the Codex phase.
- The capability-marketplace routing (route by observed reliability per repo and task type).
- Executing the A/B bakeoff: the evals infrastructure exists after v0.3.0; running it to set routing weights is separate work.
- Rework of the verify or task-reviewer evidence discipline: it is already strong (test-evidence gate, fix re-check, trust-the-diff); this spec references it, it does not change it.

## Accepted trade-off

Without Codex in this phase, builder != checker cross-family diversity is not restored; per-task and branch reviews stay Claude-only, compensated as in opus-first by fresh context per role plus the adjudication rubric and fix re-check.
The escalation valve (req. 3) buys back part of the judgment ceiling by putting Fable exactly where cheaper models are demonstrably stuck, rather than across the whole loop.
Full cross-family diversity waits for the deferred Codex phase.
