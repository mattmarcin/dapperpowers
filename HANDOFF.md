# HANDOFF — v0.3 eval suite build, paused mid-pipeline

**Updated:** 2026-07-03. **For:** the next orchestrating session (any subscription/config; likely Opus 4.8 — run at high effort per README's Orchestrator section). Read this file, then `docs/plans/2026-07-03-eval-suite.md` (the ledger — trust its checkboxes and `git log` over anything else).

## What this project is

This repo is the **dapperpowers** Claude Code plugin (folder name `dapperskills` ≠ plugin name). v0.2.0 is merged on `main` and installed user-wide in BOTH configs (`~/.claude` and `~/.claude-alt`). Current work: **v0.3.0 eval suite** on branch `feature/v0.3-evals` — a DIY A/B harness measuring plugin-vs-baseline quality/cost (native `claude plugin eval` is early-access-gated; schema undocumented; do not build against it).

## Exact state of the v0.3 build

Spec: `docs/specs/2026-07-03-eval-suite.md`. Plan/ledger: `docs/plans/2026-07-03-eval-suite.md`. BRANCH_BASE = `5fb5015` (merge-base with main).

- **Task 1 (runner) ✅** — commits `b87ba56` + fix `171e49b`. Reviewed: SPEC PASS; one Important finding (grader exit-code contract) fixed and re-review PASSED on the reviewer's own repro. `python evals/run.py --self-test` = 8/8 green. Isolation strategy B chosen with evidence (pristine CLAUDE_CONFIG_DIR breaks headless auth; baseline arm uses `claude plugin disable/enable dapperpowers` toggling — documented in `evals/README.md`).
- **Task 2 (tier-1 cases) ✅** — commit `62196e0`. Reviewed: SPEC PASS / QUALITY APPROVED. `{main,master}` auto-detect adjudication endorsed (this host's `init.defaultBranch=master`).
- **Task 3 (rate-limiter A/B case) ⬜ NOT STARTED** — the implementer dispatch was rejected when the user paused. Its brief is preserved at `docs/briefs/v03-task-3-brief.md`, ready to dispatch verbatim.
- **Deferred Minor findings** (5 from Task 1, 5 from Task 2) are recorded under each task block in the plan ledger — hand them to the branch reviewer for triage; do not fix them piecemeal.

## How to resume (follow `/dapperpowers:implement` — the skill encodes all of this)

1. Confirm state: `git log --oneline -8` on `feature/v0.3-evals`; read the plan ledger's checkboxes.
2. **Dispatch Task 3**: fresh implementer with a one-line prompt pointing at `docs/briefs/v03-task-3-brief.md`. NOTE: the brief's "report contract" names a scratchpad path from the previous session — replace the report/diff paths with YOUR session's scratchpad. In a fresh session the plugin's agents ARE registered: dispatch `dapperpowers:implementer` (this is the first session where that's possible — its model/effort honoring is itself an open verification; note the result in the ledger).
3. Review gate: record BASE before dispatch; package `git log/diff --stat/diff BASE..HEAD` to one file; fresh `dapperpowers:task-reviewer` with brief + report + diff paths. Two verdicts; no pre-judgment. Fixes → SendMessage continuation with test evidence; re-review.
4. Check the box, commit the ledger (`docs: complete v0.3 Task 3` — path-scoped).
5. **Branch review**: `dapperpowers:branch-reviewer` (model: inherit, xhigh) with spec + plan + `5fb5015..HEAD` diff file + all 10 deferred Minors. Its findings → one fresh `dapperpowers:implementer` fix wave; apply the implement skill's Fix re-check before closing.
6. **Verify gate** (`/dapperpowers:verify`): self-tests + dry-runs fresh; plus **one paid smoke trial** of one cheap tier-1 case (`python evals/run.py --case "brainstorm*" --trials 1`) to prove the loop end-to-end and record real per-trial cost in `evals/README.md` (it has a placeholder marked for this). Expected single-digit dollars. The FULL A/B suite run is user-approved only — ask before running it.
7. Merge `--no-ff` to main, push, `claude plugin marketplace update dapperpowers-dev` in BOTH configs (`CLAUDE_CONFIG_DIR="C:\Users\m\.claude"` for the base one), confirm `claude plugin details dapperpowers` shows 0.3.0. Delete `docs/briefs/` and this HANDOFF.md in the merge-prep commit if the user agrees, or leave for the next cycle.

## Standing conventions (in case memory doesn't load across the subscription switch)

- **Dispatch titles carry model·effort** — user requirement, always: `[opus·high] Task N: <name>`, `[review …]`, `[fix …]`.
- Opus 4.8 high = default implementer/reviewer; Sonnet medium (`implementer-lite`) mechanical-only; escalation ladder in the implement skill.
- Path-scoped staging AND commits everywhere (`git add <path>` + `git commit -- <path>`).
- Evidence before claims — verify skill governs all completion statements.
- No real `claude -p` spend outside the ledgered exceptions (isolation probes done; smoke trial pending at verify).

## Known open items beyond v0.3 (do not start without the user)

- Full paid A/B suite run (user decides when).
- v0.4 candidates: worktree-parallel implementers; debug-skill pattern-analysis move; Codex CLI adapter (Phase 2 seam exists: plan `Agent: codex` tag halts implement by design).
