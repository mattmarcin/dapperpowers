# dapperpowers

A distilled **brainstorm → plan → implement → verify** development flow for Claude Code, derived from the superpowers plugin but roughly one-third the process weight. Opus 4.8 orchestrates and adjudicates; fresh Opus subagents implement and review each task; a fresh subagent reviews the whole branch at xhigh at the end.

**Status:** v0.4.0, under active development — interfaces and skill names may still change.

## Orchestrator

The rule: **run the recurring orchestrating session on subscription-included Opus 4.8 by default at high effort, and reach for Fable - or the strongest metered model you have - only as bounded one-shot oracle passes fed a compiled dossier.** Opus holds the loop; Fable is the oracle you consult, not the seat you run the whole session from. Fable now lives outside the subscription as metered extra usage, and even a short oracle pass pays metered cache-read on the dossier it is handed, so each pass earns its keep by being bounded and self-contained rather than left resident. The plugin's agent definitions set the models of *dispatched* subagents, but brainstorming, planning, orchestration, and adjudication of review findings all happen in the main session, whose model the plugin cannot set. Explicit instructions — the adjudication rubric, the fix re-check, the implementer self-checks — carry the judgment this layer depends on; a weaker session still runs the pipeline, with less headroom.

The Opus loop keeps an escalation valve: when a decision is genuinely too hard for the session floor, escalate it to a bounded oracle pass on the strongest model available instead of grinding on it in-loop. The whole-branch review inherits your session model at xhigh effort. To run it - or any oracle pass - on a different model than your session, pin `model:` (and `effort:` if needed) in the relevant `agents/*.md` frontmatter, or simply run that pass on a Fable session; the split is Opus-loop by default, Fable-oracle on demand.

## Requirements

Claude Code CLI 2.1.x or later.

## Install

From GitHub:

```
claude plugin marketplace add mattmarcin/dapperpowers
claude plugin install dapperpowers@dapperpowers-dev
```

From a local checkout:

```
claude plugin marketplace add <path-to-this-repo>
claude plugin install dapperpowers@dapperpowers-dev
```

## The flow

| Skill | What it does |
|---|---|
| `/dapperpowers:brainstorm` | Idea → approved spec through one-question-at-a-time dialogue, 2–3 approaches with a recommendation, one approval gate. Writes `docs/specs/YYYY-MM-DD-<topic>.md`. |
| `/dapperpowers:plan` | Spec → executable plan: Global Constraints header + 3–6 large task blocks (files, interfaces, acceptance criteria, tests to cover, agent tier). Writes `docs/plans/YYYY-MM-DD-<topic>.md`. |
| `/dapperpowers:implement` | Orchestrates execution: fresh Opus implementer per task, fresh Opus reviewer per task (spec compliance + code quality), fixes via continuation of the same implementer, plan checkboxes as the committed progress ledger, fresh whole-branch review at xhigh at the end. |
| `/dapperpowers:verify` | Evidence before claims: line-by-line spec checklist with fresh command output, end-to-end exercise of the feature, red-green regression checks. |
| `/dapperpowers:debug` | Systematic debugging when a test fails unexpectedly or a fix won't hold: falsifiable hypothesis before editing, trace to the origin not the symptom, one change at a time, red-green verification, escalate after three failed fixes. Invoked by implementers on unexpected failure. |

## Design principles

- **Few large tasks.** A task is the smallest independently-verifiable deliverable and the largest unit an implementer can finish without context degrading (~2–10 files, own test surface). Typical feature: 3–6 tasks, not 15.
- **Spec-level plans.** Plans carry acceptance criteria and interfaces, never implementation code — Opus implementers work from specs.
- **Fixes continue the implementer.** Reviewer findings go back to the same subagent with its context intact, not to a cold fix agent.
- **Never on main.** Implementation runs on a feature branch; the branch review diffs against the recorded merge-base.
- **Opus loop, Fable oracle.** The recurring session runs on subscription Opus; the strongest metered model is consulted only as bounded one-shot oracle passes, with an escalation valve for decisions too hard for the session floor.
- **Evidence before claims.** No completion claim without fresh verification output.

Full design rationale and build history: [PLAN.md](PLAN.md).

## License

MIT — see [LICENSE](LICENSE).
