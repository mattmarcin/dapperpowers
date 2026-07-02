---
name: implement
description: Orchestrate plan execution with subagents - a fresh implementer and reviewer per task, fixes via continuation, committed plan checkboxes as the ledger, and one whole-branch review at xhigh at the end. Use when a dapperpowers plan doc is ready to execute. Its terminal state offers /dapperpowers:verify.
---

# Implement

Execute a dapperpowers plan by dispatching a fresh implementer per task, reviewing each task with a fresh Opus reviewer, routing fixes back to the same implementer, and closing with one whole-branch review at xhigh. **You** — the orchestrating session — adjudicate reviewer findings against the plan; your session should be **the strongest model available to you, run at high effort; Opus 4.8 is the expected default** (the README documents this). You never write task code yourself.

Work from the plan doc in `docs/plans/`. Read it once, in full, before anything else. If none exists, send the user to `/dapperpowers:plan`.

## Recovery first (compaction-safe)

Conversation memory does not survive compaction; the committed plan file and `git log` do. **On every start** — and after any compaction — read the plan's task checkboxes and `git log --oneline`. A task whose box is checked is DONE: never re-dispatch it. Resume at the first unchecked task. Trust the plan file and git history over recollection; re-dispatching completed tasks is the most expensive failure there is.

## Before the loop

1. **Branch safety.** Never implement on `main`/`master`. If the current branch is one of those, create a feature branch (ask first only if the user's intent is unclear). Then record `BRANCH_BASE = git merge-base <default-branch> HEAD` — the commit the branch started from. Keep it for the final review.
2. **Pre-flight conflict scan.** Read the plan once for tasks that contradict each other or the Global Constraints, and for anything the plan mandates that the review rubric treats as a defect. Surface **all** findings to the user as **one batched question** — each beside the plan text that mandates it — before dispatching anything. Clean scan → proceed silently.

## Dispatch mechanics

- Every file handoff — brief, report, diff — is a file in your scratchpad, never pasted into a prompt. Pasted bulk stays resident in your context and is re-read every turn.
- **Agent tag → subagent_type:** the plan's `Agent:` field names the agent definition. `implementer` → `dapperpowers:implementer`; `implementer-lite` → `dapperpowers:implementer-lite`; `codex` → Phase 2, not built (stop and tell the user). Reviewers are `dapperpowers:task-reviewer` and `dapperpowers:branch-reviewer`.
- **Never pass a `model` override** on any dispatch, and never let a subagent inherit your session model. The agent definitions are the single source of truth for model and effort.
- A dispatch prompt describes one task — never paste prior-task summaries or session history into it.
- When rendering any template into a dispatch prompt, strip its leading HTML comment — that comment is authoring guidance, not part of the brief.

## The per-task loop

For each unchecked task, in order:

1. **Write the brief file.** Render `implementer-brief.md`, filling its slots from the plan: scene-setting line, the task block, the Global Constraints verbatim, and the interfaces (Consumes/Produces) from completed tasks. Write it to `…/task-N-brief.md`. Exact values (numbers, signatures, strings) live only here.
2. **Record BASE = current HEAD commit.** Dispatch the agent named by the `Agent:` tag with a one-line prompt: *"Read this brief first — it is your requirements: `…/task-N-brief.md`. Follow it exactly; write your report to `…/task-N-report.md`."*
3. **Implementer contract** (enforced by the agent definition): reads the brief → returns NEEDS_CONTEXT with questions *before* changing anything if context is missing → implements with tests → commits incrementally by explicit path → writes the full report → returns only status, commits, one-line test summary, concerns.
4. **On DONE** (or DONE_WITH_CONCERNS once its concerns are addressed), build the diff file: write `git log --oneline BASE..HEAD`, `git diff --stat BASE..HEAD`, and `git diff BASE..HEAD` to one file `…/task-N-diff.md`. Dispatch a **fresh** `dapperpowers:task-reviewer` by rendering `reviewer-brief.md` (brief path + report path + diff path + BASE/HEAD + Global Constraints verbatim). Do **not** pre-judge — never tell the reviewer what not to flag or pre-rate a severity.
5. **Adjudicate the two verdicts** (spec compliance + code quality) against the plan. A finding that contradicts what the plan's text requires is the user's call: present the finding beside the plan text and ask which governs. Don't dismiss it because the plan mandates it, and don't dispatch a plan-contradicting fix without asking.
6. **Route fixes.** Critical/Important findings → **SendMessage to the same implementer subagent** (continuation, context intact — never a silent retry) with the findings. The fix report must contain the covering tests, the exact command, and its output; **re-dispatch the reviewer only once all three are present** (test-evidence gate). Minor findings → append under the task block in the plan file for branch-review triage.
7. **Both verdicts clean** → check the task's box `- [x]` (any Minor findings were already appended under its block in step 6) and commit the plan file by explicit path: `git commit -m "docs: complete Task N" -- <plan-file>`. Then move to the next task.

## Status handling and escalation

- **DONE_WITH_CONCERNS:** read the concerns before review. Address correctness/scope doubts first; note pure observations and proceed.
- **NEEDS_CONTEXT:** answer via SendMessage and let the same agent continue — do not restart it.
- **BLOCKED:** never retry unchanged. An `implementer-lite` task that is BLOCKED or fails review twice re-dispatches on `implementer` (fresh brief, same requirements). An `implementer` task that is BLOCKED or twice-failed goes back to the plan or the user — there is no higher implementation tier. Splitting an over-large task is also valid.
- **Continuous execution:** no "should I continue?" between tasks. Stop only for an unresolvable BLOCKED, a plan contradiction needing the user, or completion.

## After the last task

1. Build the whole-branch diff: `git log/diff --stat/diff` for `BRANCH_BASE..HEAD` → one file.
2. Dispatch a **fresh** `dapperpowers:branch-reviewer` (the strongest-available reviewer, xhigh) by rendering `branch-review-brief.md`: spec path, plan path, the `BRANCH_BASE..HEAD` diff file, and the accumulated Minor findings.
3. Its findings are the decision-#7 **exception**: route them to **one fresh `dapperpowers:implementer`** dispatched with the complete findings list as its brief (never one fixer per finding). That agent commits its fixes; re-check as needed.
4. **Terminal state:** report what shipped and offer the final gate:

> Branch implemented and reviewed. Before claiming done or opening a PR, run `/dapperpowers:verify`.

## Templates

- `implementer-brief.md` — rendered into the task's brief file.
- `reviewer-brief.md` — task-reviewer dispatch prompt.
- `branch-review-brief.md` — final whole-branch review dispatch prompt.

## Never

- Implement on main/master without a branch, or skip recording BRANCH_BASE.
- Re-dispatch a task the plan file already checks off.
- Pass a model override, or paste session history into a dispatch.
- Pre-judge a reviewer's findings, or skip the re-review after a fix.
- Move to the next task with an open Critical/Important finding.
- Use `git add -A`/`git add .` for the plan-file commit — stage it by path.
