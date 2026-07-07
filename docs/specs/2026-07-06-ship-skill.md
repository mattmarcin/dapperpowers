# Spec: ship skill and worktree-default implementers (v0.6.0)

**Date:** 2026-07-06
**Context:** dapperpowers ends today at verify: the branch is implemented, reviewed, and evidence-verified, but pushing, opening the PR, and shepherding CI are unstructured.
The no-mistakes project solved this space with a standalone Go gate binary; we borrow its ideas (gate semantics, committed-history validation in a disposable worktree, auto-fix vs ask-user triage, bounded CI auto-fix rounds) rather than adopting it, because dapperpowers already owns the review, fix-wave, and escalation machinery the gate needs.
This spec builds on the dual-host packaging (shared `skills/`, `.claude-plugin` + `agents/*.md` for Claude Code, `.codex-plugin` + optional `.codex/agents/*.toml` adapters for Codex) and follows the implement skill's construction: pure markdown, host-compatibility table, file-based dossiers, exact command recipes, no runtime scripts.

## Goal

Add `/dapperpowers:ship`, the terminal gate of the flow (brainstorm -> plan -> implement -> verify -> ship): it takes a verified feature branch and guarantees nothing reaches origin until rebase, deterministic checks, a fresh-context review of committed history, and finding triage are all green, then pushes, opens the PR with a generated summary, and watches CI with bounded auto-fix rounds - working identically from Claude Code and Codex sessions.
The same release makes disposable worktrees the default working surface for every dapperpowers implementer, in ship's fix waves and in the implement skill's per-task loop alike: agents never write to the user's main working tree, and every worktree is cleaned up after its commits merge back.

## Requirements

1. **New shared skill `skills/ship/SKILL.md`.**
The pipeline runs strictly in order: preflight -> sync -> disposable worktree -> deterministic checks -> fresh-context review -> triage and fix -> push -> PR -> CI watch -> terminal report.
Each step must be green before the next; no push to origin happens before every pre-push step is green.
The skill opens with a host-compatibility section and table in the same style as the implement skill, and states its defaults inline (no config file): reviewer `codex`, model `gpt-5.5`, reasoning effort `xhigh`, max 2 check-fix waves, max 2 re-review rounds, max 3 CI fix rounds.
Per-run overrides are given conversationally when invoking the skill (for example "use a claude reviewer"); the skill lists the recognized overrides.

2. **Preflight.**
Ship refuses to run on the repository's default branch.
Ship gates committed history only: a dirty working tree stops with exact instructions to commit or stash; ship never commits the user's uncommitted work itself.
`gh auth status` must succeed; on failure, stop with the command the user should run.
Record `DEFAULT_BRANCH` from `origin/HEAD` (fallback: ask the user) and `BRANCH_BASE = git merge-base origin/<DEFAULT_BRANCH> HEAD`.

3. **Sync and rebase policy.**
Run `git fetch origin` first.
Rebase onto `origin/<DEFAULT_BRANCH>` only when the branch is behind it AND the branch has no upstream on origin AND no open PR exists for it - a branch that is already on origin cannot be rebased without a force-push, which ship never does, so such a branch skips the rebase and proceeds with normal commits.
Throughout this spec, "a PR exists" means an **open** PR for the branch, checked with `gh pr list --state open --head <branch>`; closed or merged PRs do not count.
Any rebase conflict aborts the rebase (`git rebase --abort`) and stops for the user; conflict resolution touches intent and is never automated.
After any rebase, recompute `BRANCH_BASE` - the preflight value is stale once history moves.
Ship never force-pushes, under any circumstances.

4. **Disposable worktree.**
Create it with `git worktree add --detach <scratchpad>/ship-<branch> <branch>` (detached, because the main working tree has the branch checked out).
All deterministic checks and the review run in the worktree, so untracked-but-uncommitted files cannot fake a pass.
Before checks, run the project's dependency install step in the worktree (discovered the same way as the check commands); install or environment failures stop for the user rather than entering finding triage - they say nothing about the code.
Remove it with `git worktree remove` in the terminal step, including on failure paths.

5. **Deterministic checks.**
Run the project's own test, lint, and build commands, discovered from the project's own conventions (package scripts, Makefile, CI workflow definitions) - the same discovery stance verify takes; no throwaway shell scripts.
Failures become findings and enter the triage loop (req. 8).
Bound: at most 2 check-fix waves; if checks are still red after the second, stop and report.

6. **Fresh-context review.**
Compile a dossier of at most ~50k tokens: the spec (when one exists in `docs/specs/`), the plan (when one exists in `docs/plans/`), the `BRANCH_BASE..HEAD` diff written to a file (`git log --oneline`, `git diff --stat`, `git diff`), and the deterministic check output.
Render `skills/ship/review-brief.md` with those file paths and dispatch the reviewer per the matrix (req. 7).
The brief's output contract: a verdict (**Ship | Needs work**), then findings each classified **auto-fix** (mechanical, intent-preserving) or **ask-user** (touches intent, scope, or design), each with file:line evidence.
Dossier discipline applies: the reviewer reasons over the dossier and uses read-only access only to confirm cited file:line evidence, never for speculative tree exploration.

7. **Reviewer matrix and defaults.**
Default reviewer is `codex`; the user can request `claude` per run.

| Reviewer | From Claude Code | From Codex |
|---|---|---|
| `codex` (default) | `codex exec -m gpt-5.5 -c model_reasoning_effort="xhigh" --sandbox read-only -C <worktree> "<one-line prompt naming the rendered brief file>"` | `dapperpowers-ship-reviewer` custom agent when `.codex/agents/dapperpowers-ship-reviewer.toml` is present; otherwise the same `codex exec` recipe |
| `claude` (on request) | fresh `dapperpowers:ship-reviewer` subagent | `claude -p "<one-line prompt naming the rendered brief file>"`, run with `<worktree>` as the working directory; the skill warns this may incur metered charges |

For both `codex exec` and `claude -p` invocations, the working directory is the worktree; read-only behavior is mechanically enforced where the host supports it (`--sandbox read-only`, `sandbox_mode = "read-only"`) and by the brief's read-only contract where it does not (`claude -p`), matching the plugin's existing fallback-reviewer precedent.

If the chosen reviewer's CLI or agent is unavailable in the current environment, ship stops and asks the user; it never silently substitutes the other reviewer.
The skill states the cost rationale in one line: the codex default rides the Codex subscription; `claude -p` from a Codex session is metered.

8. **Triage and fix waves.**
Adjudicate findings by the implement skill's four rules (evidence-proven -> accept; contradicts spec/plan text -> user decides; stylistic -> codebase convention governs; nothing accepted or dismissed without evidence).
Accepted auto-fix findings and failed deterministic checks route to **one fresh implementer fix wave per round** (resolved through the host compatibility table, like implement's branch-review fix wave) - never fixed ad hoc by the orchestrating session.
Every fix wave runs in its own disposable worktree on a temporary branch: create it with `git worktree add -b ship/fix-<N> <scratchpad>/ship-fix-<N> <branch>` (N increments once per wave across the whole run, all phases sharing the counter), the fix implementer's brief names that worktree as its working directory, and its commits land on `ship/fix-<N>` only.
After the wave passes the fix re-check, merge it back from the main working tree with `git merge --ff-only ship/fix-<N>`, then clean up with `git worktree remove <scratchpad>/ship-fix-<N>` and `git branch -d ship/fix-<N>` - worktrees are always cleaned up after merging, and a failed `--ff-only` merge stops and reports.
No dispatched agent ever writes to the user's main working tree.
The implement skill's micro-fix exception (v0.5.0) applies unchanged in ship: the orchestrating session may commit a bounded mechanical micro-fix directly on the branch - its criteria, evidence bar, and no-self-iteration rule verbatim from the implement skill - recorded in the run file, and during CI rounds such a commit still carries the `Ship-Ci-Round: <N>` trailer.
Apply implement's fix re-check after every wave, refresh the worktree by removing and re-creating it at the new HEAD, then re-run: **every fix wave re-runs the deterministic checks first**, then the step that produced the findings - a review fix that breaks a previously green test must be caught before re-review.
Ask-user findings are presented to the user with the reviewer's evidence; decisions are recorded in the run file (req. 11).
Bound: at most 2 re-review rounds after the initial review; if the verdict is still **Needs work**, stop and report - the user is ship's escalation, and the implement skill's escalation valve triggers are not extended.

9. **Push and PR.**
First push is `git push -u origin <branch>`.
Generate the PR body into a file from the spec and diff: what changed and why, risk notes, and the verification evidence summary; create the PR with `gh pr create --title "<title>" --body-file <file>`.
The PR title matches the repository's observed convention (conventional-commit style when the recent history uses it, plain descriptive otherwise).
If an open PR already exists for the branch, skip creation and continue to CI watch.

10. **CI watch with bounded auto-fix.**
Watch with `gh pr checks --watch`.
If the repository has no checks configured, treat the CI step as green and finish.
On failure, resolve the failing check's run id from the `gh pr checks` output and pull its logs with `gh run view <run-id> --log-failed`; failures from non-Actions checks (external CI, plain status contexts) have no fetchable logs and are presented as ask-user findings instead.
Convert failures to findings, dispatch an implementer fix wave (req. 8 mechanics, including the fix re-check), push, and re-watch.
Each CI fix wave's final commit carries the trailer `Ship-Ci-Round: <N>` so rounds are countable from history.
Bound: at most 3 CI fix rounds; then stop and report the remaining failures plainly.
When all checks are green, emit the terminal report: PR URL, rounds used per phase, and any ask-user findings accepted with a note.

11. **Recovery-first state (compaction- and cross-host-safe).**
Ship keeps no persistent ledger; on every start it re-derives its position from positive evidence.
An open PR whose head matches the local branch tip means skip to CI watch - the pre-push gate demonstrably ran before that push.
Any other pushed state (pushed but no open PR, local tip differs from remote, or the branch was pushed outside ship) does NOT skip the gate: re-run the full pre-push pipeline on the current committed history, then push the delta as normal commits.
A stale ship review worktree (`git worktree list`) is removed and recreated.
A stale `ship/fix-*` worktree or unmerged `ship/fix-*` branch found on start is surfaced to the user before removal, never silently deleted - it may hold unmerged work.
CI fix-round counters recover by counting `Ship-Ci-Round:` trailers in the branch history since PR creation.
Only in-flight triage decisions live in a scratchpad run file; if it is lost, the affected findings are re-presented to the user.

12. **New reviewer agents.**
`agents/ship-reviewer.md` (Claude): `model: inherit`, `effort: xhigh`, `tools: Read, Grep, Glob, Bash`, read-only contract in the body, output contract identical to the review brief (verdict, then auto-fix/ask-user findings with file:line).
`.codex/agents/dapperpowers-ship-reviewer.toml` (optional adapter): `model_reasoning_effort = "xhigh"`, `sandbox_mode = "read-only"`, `developer_instructions` carrying the same contract.
Both defer per-run specifics to the rendered brief file, like the existing reviewer agents.

13. **Worktree-default implementers (implement skill).**
Every dispatched implementer in the implement skill works in a disposable worktree, never the user's main working tree; the micro-fix exception stays orchestrator-direct and is unaffected.
Per task N, at dispatch: `git worktree add -b dapper/task-<N> <scratchpad>/dapper-task-<N> <feature-branch>`; the rendered implementer brief names that worktree path as the working directory; the implementer's commits land on `dapper/task-<N>` only.
BASE remains the feature-branch tip at dispatch; the task reviewer's diff file is built from `BASE..HEAD` of `dapper/task-<N>`.
Fix continuations reuse the same worktree and temp branch.
Once both review verdicts are clean, merge from the main working tree with `git merge --ff-only dapper/task-<N>`, remove the worktree, delete the temp branch, and only then commit the plan checkbox - so the feature branch never advances while a task worktree is open, except by the merge itself; a failed `--ff-only` merge stops and reports.
The branch-review fix wave follows the same recipe with branch `dapper/fix-branch`.
Recovery: a stale `dapper/*` worktree or unmerged temp branch found on start is surfaced to the user before removal, never silently deleted - it may hold unmerged work.
`skills/implement/implementer-brief.md` gains a `{{WORKTREE_PATH}}` working-directory line that the rendering step fills.

14. **Flow integration.**
The verify skill's terminal state offers ship: after all evidence passes, it suggests running the dapperpowers ship skill instead of ending at "open a PR" unaided.
The README gains a ship row in the flow table and ship entries in the Compatibility section (including the optional TOML adapter note).
`scripts/validate_dual_plugin.py` passes with the new skill and agents in place.

## Non-goals

GitHub only: PR and CI steps use `gh`; GitLab/Bitbucket are out of scope.
No pre-push hook or other mechanical enforcement; the gate is workflow discipline (verify hands off to ship, agents are instructed to push only through ship).
No configuration files; defaults live in the skill text, overrides are conversational and per-run.
No force-push and no post-PR rebase machinery.
Ship does not re-prove the feature; verify owns evidence that the feature works, ship gates the release of an already-verified branch.

## Global Constraints

- Reviewer default, exact: `codex`, model `gpt-5.5`, reasoning effort `xhigh`, sandbox `read-only`.
- Codex reviewer command from Claude Code, exact: `codex exec -m gpt-5.5 -c model_reasoning_effort="xhigh" --sandbox read-only -C <worktree> "<prompt>"`.
- Round bounds, exact: 2 check-fix waves, 2 re-review rounds, 3 CI fix rounds.
- CI fix-round commit trailer, exact: `Ship-Ci-Round: <N>`.
- "A PR exists" everywhere means an open PR: `gh pr list --state open --head <branch>`.
- Review verdicts, exact strings: `Ship`, `Needs work`; finding classes, exact strings: `auto-fix`, `ask-user`.
- Review worktree creation, exact: `git worktree add --detach <scratchpad>/ship-<branch> <branch>`.
- Ship fix-wave worktree, exact: `git worktree add -b ship/fix-<N> <scratchpad>/ship-fix-<N> <branch>`; merge back, exact: `git merge --ff-only ship/fix-<N>`; cleanup after merging, exact: `git worktree remove <scratchpad>/ship-fix-<N>` then `git branch -d ship/fix-<N>`.
- Implement task worktree, exact: `git worktree add -b dapper/task-<N> <scratchpad>/dapper-task-<N> <feature-branch>`; merged only after both review verdicts are clean with `git merge --ff-only dapper/task-<N>`; worktree and temp branch removed after merging.
- No dispatched agent ever writes to the user's main working tree; every worktree is cleaned up after its commits merge.
- Never force-push; never rebase after a PR exists; never commit the user's uncommitted work.
- The skill, brief, and agent files follow existing repo conventions: sentence-per-line markdown, plain dash `-` (never an em dash), host-compatibility table in the skill header area.
